use super::*;
#[derive(Deserialize)]
pub(super) struct Labels {
    pub objects: HashMap<String, String>,
    pub bright: Vec<(u32, String)>,
    pub light: HashMap<String, String>,
    pub phase: HashMap<String, String>,
    guidance: HashMap<String, Vec<String>>,
    pub directions: HashMap<String, String>,
}
pub(super) static LABELS: LazyLock<Labels> =
    LazyLock::new(|| serde_json::from_str(include_str!("../../data/labels.json")).unwrap());
impl Request {
    pub fn tr(&self, zh: &str, en: &str) -> String {
        match self.lang() {
            "both" => format!("{zh} · {en}"),
            "zh" => zh.into(),
            _ => en.into(),
        }
    }
    pub fn compass(&self, key: &str) -> String {
        self.tr(&LABELS.directions[key], key).replace(" · ", " ")
    }
    pub fn coords(&self) -> [String; 2] {
        [
            format!(
                "{:.3}° {}",
                self.lat.abs(),
                self.compass(if self.lat >= 0. { "N" } else { "S" })
            ),
            format!(
                "{:.3}° {}",
                self.lon.abs(),
                self.compass(if self.lon >= 0. { "E" } else { "W" })
            ),
        ]
    }
}
pub fn notes(r: &Request, s: &Sky, k: usize, plates: &[Value]) -> Value {
    use std::fmt::Write;
    let classic = r.lang() == "classic";
    let tr = |z: &str, e: &str| if classic { z.to_owned() } else { r.tr(z, e) };
    let loc = |p: crate::Point| {
        let key = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][((p.az + 22.5) / 45.) as usize % 8];
        let dir = if classic {
            LABELS.directions[key].clone()
        } else {
            r.compass(key)
        };
        format!(
            "{dir} {:.1}°   /   {:+.1}°",
            (p.az * 10.).round_ties_even() % 3600. / 10.,
            p.alt
        )
    };
    let state = [s.light, s.polar]
        .into_iter()
        .filter(|v| !v.is_empty())
        .map(|v| tr(v, &LABELS.light[v]))
        .collect::<Vec<_>>()
        .join(" · ");
    let approx = if r.approx {
        tr("约", "Approx.") + " "
    } else {
        String::new()
    };
    let stamp = format!(
        "{approx}{}   UTC{}    /    {:.3}°, {:.3}°",
        r.civil.local.format("%Y.%m.%d   %H:%M:%S"),
        offset(r.civil.offset_seconds),
        r.lat,
        r.lon
    );
    let mut moon = format!(
        "{} · {} {:.1}%",
        tr(s.moon, &LABELS.phase[s.moon]),
        tr("受照", "lit"),
        s.fraction * 100.
    );
    if s.positions["Moon"].alt < 0. {
        moon.push_str(&format!(" · {}", tr("地平线下", "below horizon")))
    }
    let rows = [
        (
            format!("{state} · {}", tr("太阳", "Sun")),
            loc(s.positions["Sun"]),
        ),
        (moon, loc(s.positions["Moon"])),
    ];
    let bright: Vec<_> = s
        .chart
        .stars
        .iter()
        .rev()
        .filter_map(|v| {
            let name = &LABELS.bright.iter().find(|b| b.0 == v.hip)?.1;
            Some((
                if classic {
                    name.clone()
                } else {
                    tr(&LABELS.objects[name], name)
                },
                loc(v.point),
            ))
        })
        .take(3)
        .collect();
    let bodies = r.bodies(s);
    let mut worlds: Vec<_> = bodies
        .iter()
        .copied()
        .filter(|&n| n != "Moon" && n != "Sun")
        .map(|n| (tr(&LABELS.objects[n], n), loc(s.positions[n])))
        .collect();
    let mut legend = vec![];
    let mut symbol = |label: String, stroke: &str, fill: &str| {
        legend.push(json!({"label":label,"stroke":stroke,"fill":fill}))
    };
    let circle = "M1 5C1 2.79 2.79 1 5 1C7.21 1 9 2.79 9 5C9 7.21 7.21 9 5 9C2.79 9 1 7.21 1 5Z";
    let dot = "M3 5C3 2.3 7 2.3 7 5C7 7.7 3 7.7 3 5Z";
    symbol(
        tr(
            "星点越大，星表亮度越高。圆心是天顶，外缘是地平线。",
            "Larger stars are brighter. Centre: zenith. Rim: horizon.",
        ),
        "",
        &format!("M0 5C0 4 1.5 4 1.5 5C1.5 6 0 6 0 5Z{dot}"),
    );
    if worlds.is_empty() {
        worlds.push((
            tr(
                "水金火木土均在地平线下",
                "All five planets are below the horizon",
            ),
            String::new(),
        ))
    } else if k == 2 {
        symbol(
            tr(
                "行星用小圆点表示，不带外环。",
                "Planets appear as dots without rings.",
            ),
            "",
            dot,
        )
    } else {
        symbol(
            tr("带环圆点表示行星。", "Ringed dots mark planets."),
            circle,
            dot,
        )
    }
    if bodies.contains(&"Moon") {
        let mut disk = String::new();
        for (i, [x, y]) in s.lunar_shape.iter().enumerate() {
            write!(
                disk,
                "{}{:.3} {:.3}",
                if i == 0 { 'M' } else { 'L' },
                x * 4. + 5.,
                y * 4. + 5.
            )
            .unwrap()
        }
        disk.push('Z');
        symbol(
            tr(
                "月盘亮面朝向太阳，大小经过放大。",
                "The enlarged Moon faces the Sun on its lit side.",
            ),
            circle,
            &disk,
        )
    }
    if bodies.contains(&"Sun") {
        symbol(
            tr("带短射线的圆盘表示太阳。", "Short rays mark the Sun."),
            "M5 0L5 2M5 8L5 10M0 5L2 5M8 5L10 5M1 1L3 3M7 7L9 9M1 9L3 7M7 3L9 1",
            dot,
        )
    }
    if k != 2 && r.enabled("lines") {
        symbol(
            tr("星间折线勾勒星座。", "Lines trace constellations."),
            "M0 7L3 2L6 6L10 3",
            "",
        )
    }
    if k == 0 || k == 3 {
        symbol(
            tr(
                "同心圆与辐射线每格分别为高度和方位的 15°。",
                "Circles and spokes mark 15° of altitude and azimuth.",
            ),
            &format!("{circle}M0 5L10 5M5 0L5 10"),
            "",
        )
    }
    if !plates.is_empty() {
        symbol(
            tr(
                "古典版画描绘星座形象。",
                "Engravings illustrate constellations.",
            ),
            "M1 8L5 2L9 8ZM3 8L6 4M5 8L7 5",
            "",
        )
    }
    if (3..=5).contains(&k) {
        symbol(
            tr(
                "黄道曲线标示太阳的周年视路径。",
                "The ecliptic traces the annual path of the Sun.",
            ),
            "M0 8C3 0 7 7 10 2",
            "",
        )
    }
    if k == 4 {
        symbol(
            tr("虚线标示天赤道。", "Dashes mark the celestial equator."),
            "M0 7L3 6M4 5L6 4M7 3L10 2",
            "",
        )
    }
    if k == 3 && r.enabled("labels") {
        symbol(
            if classic {
                "英文标注部分星体名称。".into()
            } else {
                tr("标注部分星体名称。", "Selected objects are labelled.")
            },
            "M2 9L5 1L8 9M3 6L7 6",
            "",
        )
    }
    let lang = if classic { "zh" } else { r.lang() };
    json!({"title":tr("那一天的天空","The sky that day"),"axes":tr("方位   /   高度","Azimuth / Altitude"),
        "key":tr("星体图例","Legend"),"method":tr("观测口径","Observing notes"),
        "page":if classic{"SKY NOTES    /    02"}else{"02"},"stamp":stamp,"state":state,
        "groups":[[tr("日月","Sun and Moon"),rows],[tr("地平线上方的行星","Planets above the horizon"),worlds],[tr("亮星选录 · 按星表亮度","Bright stars by catalogue magnitude"),bright]],
        "legend":legend,"guidance":LABELS.guidance[lang]})
}
