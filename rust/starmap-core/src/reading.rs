use crate::{
    frames::Frame,
    math::*,
    observe::{Observer, Point},
    spk::Kernel,
};
use anyhow::Result;
use std::f64::consts::{FRAC_PI_2, PI};

pub fn sunlight(alt: f64) -> &'static str {
    for (limit, label) in [
        (0., "白昼"),
        (-6., "民用晨昏"),
        (-12., "航海晨昏"),
        (-18., "天文晨昏"),
    ] {
        if alt >= limit {
            return label;
        }
    }
    "夜间"
}
pub fn phase_name(phase: f64) -> &'static str {
    let q = phase.rem_euclid(360.) / 90.;
    let d = phase.rem_euclid(90.);
    let step = if d <= 6. {
        0
    } else if d >= 84. {
        2
    } else {
        1
    };
    [
        "新月",
        "蛾眉月",
        "上弦月",
        "盈凸月",
        "满月",
        "亏凸月",
        "下弦月",
        "残月",
    ][(2 * q.floor() as usize + step) % 8]
}
pub fn limb_angle(moon: Point, sun: Point) -> f64 {
    let (h, a) = (moon.alt.to_radians(), moon.az.to_radians());
    let (s, d) = (sun.alt.to_radians(), sun.az.to_radians() - a);
    let z = FRAC_PI_2 - h;
    let up = h.cos() * s.sin() - h.sin() * s.cos() * d.cos();
    let across = s.cos() * d.sin() * if z == 0. { 1. } else { z / z.sin() };
    (up * a.cos() + across * a.sin())
        .atan2(up * a.sin() - across * a.cos())
        .to_degrees()
}
pub fn lunar_shape(fraction: f64, angle: f64) -> Vec<[f64; 2]> {
    let (s, c) = angle.to_radians().sin_cos();
    (0..194)
        .map(|i| {
            let j = i.min(193 - i);
            let t = PI * (j as f64 / 96. - 0.5);
            let x = t.cos() * if i < 97 { 1. } else { 1. - 2. * fraction };
            let y = t.sin();
            [c * x - s * y, s * x + c * y]
        })
        .collect()
}
pub(crate) fn moon_phase(k: &Kernel, f: &Frame) -> Result<f64> {
    let earth = Observer::new(k, f, false)?;
    let longitude = |id| -> Result<f64> {
        let [x, y, _] = mv(f.ecliptic, earth.body(k, f.et, id)?);
        Ok(y.atan2(x))
    };
    Ok((longitude(301)? - longitude(10)?)
        .to_degrees()
        .rem_euclid(360.))
}
pub(crate) fn polar_day(k: &Kernel, lat: f64, lon: f64, day: [i64; 2]) -> Result<&'static str> {
    if lat.abs() < 65. {
        return Ok("");
    }
    let height = |t: f64| -> Result<f64> {
        let f = Frame::new(t, lat, lon);
        let obs = Observer::new(k, &f, true)?;
        Ok(Point::new(f.local, obs.body(k, f.et, 10)?).alt)
    };
    // Include both civil midnights, even on 23/25-hour days. Search the
    // first and last intervals too, where an extremum need not be bracketed.
    let (start, end) = (day[0] as f64, day[1] as f64);
    let mut samples = vec![];
    let mut t = start;
    loop {
        samples.push((t, height(t)?));
        if t == end {
            break;
        }
        t = (t + 7200.).min(end);
    }
    let mut extrema = [f64::NEG_INFINITY; 2];
    for (j, sign) in [-1., 1.].into_iter().enumerate() {
        let score = |i: usize| sign * samples[i].1;
        for i in 0..samples.len() {
            extrema[j] = extrema[j].max(score(i));
            if (i > 0 && score(i) < score(i - 1))
                || (i + 1 < samples.len() && score(i) < score(i + 1))
            {
                continue;
            }
            let mut a = samples[i.saturating_sub(1)].0;
            let mut b = samples[(i + 1).min(samples.len() - 1)].0;
            while b - a > 0.1 {
                let d = (b - a) / 3.;
                if sign * height(a + d)? < sign * height(b - d)? {
                    a += d;
                } else {
                    b -= d;
                }
            }
            extrema[j] = extrema[j].max(sign * height((a + b) / 2.)?);
        }
    }
    Ok(if extrema[0] <= 0. {
        "极昼"
    } else if extrema[1] < 0. {
        "极夜"
    } else {
        ""
    })
}
