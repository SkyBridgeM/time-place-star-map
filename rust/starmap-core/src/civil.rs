//! Offline boundary lookup and civil time resolution without changing process TZ.
use anyhow::{Context, Result, bail, ensure};
use chrono::{Datelike, NaiveDateTime, Timelike};
use jiff::tz::{AmbiguousOffset, TimeZone};
use std::{io::Read, sync::LazyLock};

static ZONES: LazyLock<Vec<u8>> = LazyLock::new(|| {
    let mut data = Vec::new();
    flate2::read::GzDecoder::new(&include_bytes!("../data/zones.bin.gz")[..])
        .read_to_end(&mut data)
        .expect("embedded boundary data");
    data
});
fn int(b: &[u8]) -> i32 {
    i32::from_le_bytes(b[..4].try_into().unwrap())
}
fn inside(mut rings: &[u8], x: f64, y: f64) -> bool {
    let mut yes = false;
    while !rings.is_empty() {
        let size = int(rings) as usize * 8;
        let ring = &rings[4..4 + size];
        rings = &rings[4 + size..];
        let point = |b: &[u8]| (int(b) as f64, int(&b[4..]) as f64);
        let (mut a, mut b) = point(&ring[size - 8..]);
        for q in ring.chunks_exact(8) {
            let (c, d) = point(q);
            if (b > y) != (d > y) && x < a + (y - b) * (c - a) / (d - b) {
                yes = !yes;
            }
            (a, b) = (c, d);
        }
    }
    yes
}

pub fn timezone_at(lat: f64, lon: f64) -> Option<String> {
    if !(-90.0..=90.0).contains(&lat) || !(-180.0..=180.0).contains(&lon) {
        return None;
    }
    // Probe just inside the map at its open edges.
    let (x, y) = (
        lon.clamp(-179.9999999, 179.9999999) * 1e6,
        lat.clamp(-89.9999999, 89.9999999) * 1e6,
    );
    let mut zones = ZONES.as_slice();
    while !zones.is_empty() {
        let start = 21 + zones[20] as usize;
        let end = start + int(&zones[16..]) as usize;
        if x >= int(zones) as f64
            && x <= int(&zones[8..]) as f64
            && y >= int(&zones[4..]) as f64
            && y <= int(&zones[12..]) as f64
            && inside(&zones[start..end], x, y)
        {
            let name = std::str::from_utf8(&zones[21..start]).ok()?;
            if jiff_tzdb::get(name).is_some() {
                return Some(name.into());
            }
        }
        zones = &zones[end..];
    }
    let hours = (lon / 15.).round() as i32;
    Some(if hours == 0 {
        "Etc/GMT".into()
    } else {
        format!("Etc/GMT{:+}", -hours)
    })
}

pub fn resolve_timezone(lat: f64, lon: f64, explicit: Option<&str>) -> Result<String> {
    if let Some(zone) = explicit.filter(|s| !s.is_empty()) {
        timezone(zone)?;
        return Ok(zone.into());
    }
    timezone_at(lat, lon).context("Could not resolve an IANA timezone")
}

fn timezone(zone: &str) -> Result<TimeZone> {
    let (name, bytes) = jiff_tzdb::get(zone)
        .filter(|(n, _)| *n == zone)
        .context("invalid IANA timezone")?;
    Ok(TimeZone::tzif(name, bytes)?)
}
fn clock(s: &str) -> Result<i32> {
    let mut fields = s.trim_start_matches(['-', '+']).split(':');
    let h: i32 = fields.next().context("hour")?.parse()?;
    let m: i32 = fields.next().unwrap_or("0").parse()?;
    let sec: i32 = fields.next().unwrap_or("0").parse()?;
    ensure!(
        m < 60 && sec < 60 && h <= 167 && fields.next().is_none(),
        "invalid clock"
    );
    Ok((h * 3600 + m * 60 + sec) * if s.starts_with('-') { -1 } else { 1 })
}
fn offset(s: &str) -> Result<i32> {
    let s = s.trim();
    ensure!(
        s.len() == 6
            && s.is_ascii()
            && s.starts_with(['+', '-'])
            && &s[3..4] == ":"
            && [&s[1..3], &s[4..]]
                .iter()
                .all(|s| s.bytes().all(|x| x.is_ascii_digit())),
        "utc_offset must be ±HH:MM"
    );
    let v = clock(s)?;
    ensure!(v.abs() < 86400, "invalid utc_offset");
    Ok(v)
}
#[derive(Debug, Clone)]
pub struct Civil {
    pub utc: i64,
    pub offsets: Vec<i32>,
    pub local: NaiveDateTime,
    pub offset_seconds: i32,
    pub fold: u8,
    pub zone: String,
    pub(crate) day: [i64; 2],
}
pub fn parse_local_datetime(
    date: &str,
    time: &str,
    zone: &str,
    fold: Option<u8>,
    utc_offset: Option<&str>,
) -> Result<Civil> {
    ensure!(fold.is_none_or(|i| i <= 1), "fold must be 0 or 1");
    let expected = utc_offset.map(offset).transpose()?;
    ensure!(
        date.split('-').next().is_some_and(|y| y.len() == 4)
            && date
                .split('-')
                .enumerate()
                .all(|(i, s)| (i == 0 || (1..=2).contains(&s.len()))
                    && s.bytes().all(|c| c.is_ascii_digit()))
            && time
                .split(':')
                .all(|p| (1..=2).contains(&p.len()) && p.bytes().all(|c| c.is_ascii_digit())),
        "invalid date/time"
    );
    let text = format!("{date} {time}");
    let dt = NaiveDateTime::parse_from_str(&text, "%Y-%m-%d %H:%M:%S")
        .or_else(|_| NaiveDateTime::parse_from_str(&text, "%Y-%m-%d %H:%M"))?;
    ensure!(
        dt.and_utc().timestamp_subsec_nanos() == 0 && (1..=9999).contains(&dt.year()),
        "invalid second or unsupported year"
    );
    let tz = timezone(zone)?;
    let date = jiff::civil::Date::new(dt.year() as i16, dt.month() as i8, dt.day() as i8)?;
    let time = date.at(dt.hour() as i8, dt.minute() as i8, dt.second() as i8, 0);
    let choices = match tz.to_ambiguous_timestamp(time).offset() {
        AmbiguousOffset::Gap { .. } => bail!("nonexistent civil time"),
        AmbiguousOffset::Unambiguous { offset } => vec![offset.seconds()],
        AmbiguousOffset::Fold { before, after } => vec![before.seconds(), after.seconds()],
    };
    let midnight = |d: jiff::civil::Date| -> Result<i64> {
        Ok(tz
            .to_ambiguous_timestamp(d.at(0, 0, 0, 0))
            .compatible()?
            .as_second())
    };
    let fold = match choices.len() {
        0 => bail!("nonexistent civil time"),
        1 => fold.unwrap_or(0),
        _ => match fold {
            Some(i) => i,
            None => {
                let off = expected.context("ambiguous civil time: supply fold or utc_offset")?;
                choices
                    .iter()
                    .position(|v| *v == off)
                    .context("utc_offset conflicts with ambiguous time")? as u8
            }
        },
    };
    let offset_seconds = choices[if choices.len() == 1 { 0 } else { fold as usize }];
    ensure!(
        expected.is_none_or(|v| v == offset_seconds),
        "utc_offset conflicts with IANA timezone"
    );
    Ok(Civil {
        utc: dt.and_utc().timestamp() - i64::from(offset_seconds),
        local: dt,
        offsets: choices,
        offset_seconds,
        fold,
        zone: zone.into(),
        day: [midnight(date)?, midnight(date.tomorrow()?)?],
    })
}
