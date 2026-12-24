use super::*;
const MUSEUM: Disc = Disc(210., 245., 172.);
const ARCHIVE: Disc = Disc(210., 253., 172.);

impl Canvas<'_> {
    pub(super) fn legacy(&mut self, png: bool) -> Result<()> {
        let r = self.r;
        let dt = r.civil.local;
        let classic = r.lang() == "classic";
        let both = r.lang() == "both";
        let date = |fmt: &str| {
            if classic {
                dt.format(fmt).to_string()
            } else {
                let en = if fmt == "%d %B %Y" {
                    dt.format(fmt).to_string()
                } else {
                    dt.format("%d %b %Y").to_string().to_uppercase()
                };
                r.tr(&dt.format("%Y年%-m月%-d日").to_string(), &en)
            }
        };
        let time = format!("{}  UTC{}", r.time(), offset(r.civil.offset_seconds));
        let coords = r.coords();
        match self.d.idx {
            0 => {
                let ink = "#183a30";
                let gold = "#907243";
                self.fill(MUSEUM, ink);
                self.ring(MUSEUM, ink, 0.4, 1.);
                for (radius, c, w) in [(189., ink, 0.52), (187.4, ink, 0.2), (177.5, gold, 0.25)] {
                    self.ring(Disc(210., 245., radius), c, w, 1.)
                }
                self.grid(MUSEUM, "#ead5a4", 0.34);
                self.plates()?;
                self.chart(MUSEUM)?;
                self.ticks(MUSEUM, ink)?;
                let atlas = if classic {
                    "A T L A S   C A E L E S T I S".into()
                } else {
                    r.tr("天文星图", "CELESTIAL ATLAS")
                };
                self.text([19., 26.], &atlas, 6., ink, 'b', 0., 230., 0.)?;
                self.text(
                    [401., 27.],
                    &date("%d %B %Y"),
                    if both { 8. } else { 9. },
                    ink,
                    'i',
                    1.,
                    180.,
                    0.,
                )?;
                self.text([401., 38.], &time, 5.3, ink, 'b', 1., 99., 0.7)?;
                self.text(
                    [210., 570.],
                    &coords.join("    "),
                    5.7,
                    gold,
                    'b',
                    0.5,
                    380.,
                    0.92,
                )
            }
            1 => {
                let red = "#ce331e";
                let ink = "#24201b";
                let d = Disc(210., 329., 192.);
                self.fill(d, red);
                self.ring(d, red, 0.2, 1.);
                self.chart(d)?;
                let sky = match self.s.light {
                    "白昼" => "DAY SKY",
                    "夜间" => "NIGHT SKY",
                    _ => "TWILIGHT",
                };
                self.text(
                    [19., 131.],
                    &r.tr(self.s.light, sky),
                    5.2,
                    ink,
                    'H',
                    0.,
                    280.,
                    0.8,
                )?;
                self.text([401., 119.], &date("%d.%m.%Y"), 9.6, ink, 'H', 1., 94., 0.)?;
                self.text([401., 131.], &time, 5.6, ink, 'h', 1., 99., 0.45)?;
                self.line([19., 541.], [401., 541.], ink, 0.38, 1.);
                self.text(
                    [401., 566.],
                    &coords.join("    "),
                    if both { 5.5 } else { 6.4 },
                    red,
                    'H',
                    1.,
                    97.,
                    0.,
                )
            }
            2 => {
                let im = self
                    .textures
                    .galaxy(self.d, self.s.chart.pole, &r.quality, png)?;
                self.page.push(Item::Image([-3., 26., 426., 426.], im));
                let disc = Disc(210., 239., 187.);
                self.ring(disc, "#b4e3ff", 0.27, 0.76);
                self.chart(disc)?;
                let stamp = if classic {
                    date("%d %b %Y").to_uppercase()
                } else {
                    date("%d %b %Y")
                };
                self.text(
                    [210., 567.],
                    &format!(
                        "{stamp}   ·   {}   UTC{}",
                        r.time(),
                        offset(r.civil.offset_seconds)
                    ),
                    7.,
                    "#f6d7a1",
                    'b',
                    0.5,
                    380.,
                    0.,
                )
            }
            _ => {
                let (fg, a, g) = ("#e0f4e7", "#ffb360", "#7fc3bc");
                if !self.d.preview {
                    self.dot([210., 253.], 172., Ink::solid(&self.d.colors[1])?)
                }
                self.grid(ARCHIVE, g, 0.45);
                self.ring(ARCHIVE, g, 0.38, 1.);
                self.ring(Disc(210., 253., 177.), g, 0.22, 1.);
                self.chart(ARCHIVE)?;
                self.ticks(ARCHIVE, g)?;
                self.text([400., 29.], &date("%Y.%m.%d"), 8., a, 'm', 1., 92., 0.)?;
                self.text([400., 46.], &time, 6., fg, 'm', 1., 99., 0.)?;
                self.line([20., 462.], [400., 462.], g, 0.32, 1.);
                let n = self.s.chart.stars.len();
                let count = if n >= 1000 {
                    format!("{},{:03}", n / 1000, n % 1000)
                } else {
                    n.to_string()
                };
                for (x, k, v) in [
                    (20., r.tr("纬度", "LATITUDE"), &coords[0]),
                    (151., r.tr("经度", "LONGITUDE"), &coords[1]),
                    (289., r.tr("恒星 ≤ 6.5 等", "STARS  ≤  6.5 MAG"), &count),
                ] {
                    self.text([x, 478.], &k, 5., g, 'm', 0., 111., 0.36)?;
                    self.text([x, 496.], v, 10.2, fg, 'm', 0., 111., 0.)?
                }
                self.line([20., 509.], [400., 509.], g, 0.26, 1.);
                self.line([20., 525.], [38., 525.], a, 0.64, 1.);
                self.text(
                    [43., 527.],
                    &r.tr("黄道", "ECLIPTIC"),
                    5.5,
                    a,
                    'm',
                    0.,
                    150.,
                    0.,
                )?;
                self.text(
                    [400., 527.],
                    if r.long() {
                        "HIPPARCOS   /   DE440"
                    } else {
                        "HIPPARCOS   /   DE440S"
                    },
                    5.5,
                    g,
                    'm',
                    1.,
                    180.,
                    0.,
                )
            }
        }
    }
    fn grid(&mut self, d: Disc, c: &str, a: f32) {
        for j in 1..6 {
            self.ring(Disc(d.0, d.1, d.2 * j as f32 / 6.), c, 0.19, a)
        }
        for j in 0..12 {
            let t = PI * j as f32 / 12.;
            let mut p = PathBuilder::new();
            segment(&mut p, d.radial(t, d.2), d.radial(t, -d.2));
            self.stroke(p, c, 0.19, a, 3)
        }
    }
    fn ticks(&mut self, d: Disc, c: &str) -> Result<()> {
        let mut p = PathBuilder::new();
        for j in 0..360 {
            let t = j as f32 * TAU / 360.;
            let l = if j % 30 == 0 {
                4.
            } else if j % 5 == 0 {
                2.6
            } else {
                1.9
            };
            segment(&mut p, d.radial(t, d.2 + 1.), d.radial(t, d.2 + l))
        }
        self.stroke(p, c, 0.18, 1., 8);
        for j in 0..24 {
            let cardinal = j % 6 == 0;
            let label = if cardinal {
                self.r.compass(["N", "E", "S", "W"][j / 6])
            } else {
                format!("{}°", j * 15)
            };
            let (radius, dy, size, font, color) = if self.d.idx == 0 {
                (
                    182.5,
                    1.55,
                    if !cardinal {
                        4.8
                    } else if self.r.lang() == "both" {
                        4.3
                    } else {
                        5.9
                    },
                    'b',
                    c,
                )
            } else {
                (
                    187.,
                    2.,
                    if cardinal { 7. } else { 4.9 },
                    'm',
                    if cardinal { "#ffb360" } else { c },
                )
            };
            let [x, y] = d.radial(j as f32 * PI / 12., radius);
            self.text([x, y + dy], &label, size, color, font, 0.5, 31., 0.)?
        }
        Ok(())
    }
    fn plates(&mut self) -> Result<()> {
        if !self.r.enabled("engravings") {
            return Ok(());
        }
        let expanded = self.r.enabled("expanded");
        let modern = expanded || self.r.lang() != "classic";
        let mut markers: Vec<_> = self
            .r
            .bodies(self.s)
            .iter()
            .map(|n| {
                (
                    MUSEUM.point(self.s.visible[n]),
                    if *n == "Moon" { 6. } else { 4. },
                )
            })
            .collect();
        markers.extend(
            self.s
                .chart
                .stars
                .iter()
                .filter(|s| s.mag < 1.5)
                .map(|s| (MUSEUM.point(s.point.xy), 3.)),
        );
        let mut reserved = vec![];
        let mut used: Vec<Disc> = vec![];
        for (i, (crop, key, name, width)) in [
            ([0, 0, 640, 555], "UMa", "Ursa Major", 88.),
            ([640, 0, 1280, 555], "Cyg", "Cygnus", 76.),
            ([0, 560, 560, 1280], "Ori", "Orion", 75.),
            ([568, 565, 1280, 1280], "Peg", "Pegasus", 103.),
            ([8, 48, 405, 350], "Leo", "Leo", 78.),
            ([485, 40, 765, 384], "Lyr", "Lyra", 44.),
            ([837, 64, 1250, 340], "Tau", "Taurus", 70.),
            ([15, 435, 395, 799], "Sco", "Scorpius", 75.),
            ([433, 438, 815, 789], "Car", "Carina", 70.),
            ([846, 431, 1246, 790], "Pav", "Pavo", 65.),
            ([13, 833, 407, 1225], "Phe", "Phoenix", 62.),
            ([420, 884, 834, 1170], "Dor", "Dorado", 58.),
            ([848, 834, 1232, 1214], "Aql", "Aquila", 58.),
        ]
        .into_iter()
        .take(if expanded { 13 } else { 4 })
        .enumerate()
        {
            let Some(&centre) = self.s.chart.centres.get(key) else {
                continue;
            };
            let [u, v] = centre.map(|v| v as f32 * MUSEUM.2);
            let ratio = (crop[3] - crop[1]) as f32 / (crop[2] - crop[0]) as f32;
            let mut caption = if self.r.enabled("labels") {
                self.r.tr(&LABELS.objects[name], name)
            } else {
                String::new()
            };
            let (Disc(x, y, w), rect) = if modern {
                let caption_w = self.width(&caption, 5.5, 'i')?;
                let Some((disc, rect)) =
                    plate_layout([u, v], width, ratio, caption_w, &reserved, &markers)
                else {
                    continue;
                };
                reserved.push(rect);
                (disc, Some(rect))
            } else {
                let factor = ((172. - width * 0.59) / u.hypot(v).max(1.)).min(1.);
                let (x, y) = (210. + factor * u, 245. + factor * v);
                if used
                    .iter()
                    .any(|d| (x - d.0).hypot(y - d.1) < (width + d.2) * 0.44)
                {
                    continue;
                }
                if (x - 210.).hypot(y + width * ratio * 0.5 + 4. - 245.) >= 162. {
                    caption.clear()
                }
                (Disc(x, y, width), None)
            };
            let h = w * ratio;
            used.push(Disc(x, y, w));
            self.plates
                .push(json!({"key":key,"caption":caption,"rect":rect}));
            let im = self
                .textures
                .plate(usize::from(i >= 4), crop, &self.d.colors[5])?;
            self.page
                .push(Item::Image([x - w / 2., y - h / 2., w, h], im));
            self.text(
                [x, y + h * 0.5 + if modern { 5.7 } else { 4. }],
                &caption,
                5.5,
                "#faf1d9",
                'i',
                0.5,
                180.,
                0.,
            )?
        }
        Ok(())
    }
}
fn plate_layout(
    [u, v]: [f32; 2],
    width: f32,
    ratio: f32,
    caption: f32,
    reserved: &[Bounds],
    markers: &[([f32; 2], f32)],
) -> Option<(Disc, Bounds)> {
    for factor in [1., 0.84, 0.68] {
        let w = width * factor;
        let h = w * ratio;
        let half = w.max(caption) / 2.;
        for inset in [0., 8., 16.] {
            let scale = (1. - inset / u.hypot(v).max(1.)).max(0.);
            let (x, y) = (210. + u * scale, 245. + v * scale);
            let bottom = y + h / 2. + if caption > 0. { 8. } else { 0. };
            let rect = Bounds(x - half, x + half, y - h / 2., bottom);
            if rect.inside(MUSEUM)
                && rect.clear(reserved, 2.)
                && (caption == 0.
                    || !markers.iter().any(|&([a, b], pad)| {
                        (x - a).abs() < caption / 2. + pad && (bottom - 4. - b).abs() < pad + 4.
                    }))
            {
                return Some((Disc(x, y, w), rect));
            }
        }
    }
    None
}
