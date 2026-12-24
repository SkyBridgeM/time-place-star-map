use super::*;

const FOLIO: Disc = Disc(210., 236., 158.);
const ORIENTAL: Disc = Disc(186., 258., 148.);
const HORIZON: Disc = Disc(210., 260., 176.);
const MERIDIAN: Disc = Disc(236., 224., 156.);
const PAPER: &str = "@0";
const INK: &str = "@1";
const TITLE: &str = "@3";
const ACCENT: &str = "@4";
const GRID: &str = "@5";

fn vertical(title: &str, lang: &str) -> bool {
    let is_han = |c: char| matches!(c as u32,0x3400..=0x9fff|0xf900..=0xfaff|0x20000..=0x323af);
    lang != "en" && (1..=8).contains(&title.chars().count()) && title.chars().all(is_han)
}
impl Canvas<'_> {
    pub(super) fn modern(&mut self) -> Result<()> {
        let r = self.r;
        let dt = r.civil.local;
        let date = dt.format("%Y.%m.%d");
        let time = format!("{} UTC{}", r.time(), offset(r.civil.offset_seconds));
        let coords = r.coords();
        let s = self.s;
        let phase = r.tr(s.moon, &LABELS.phase[s.moon]);
        let state = r.tr(s.light, &LABELS.light[s.light]);
        let count = s.chart.stars.len();
        let secondary = if self.d.colors == self.d.original {
            GRID
        } else {
            INK
        };
        match self.d.idx {
            4 => {
                for (y, w) in [(34., 0.55), (36.2, 0.18), (434., 0.55), (436.4, 0.18)] {
                    self.line([24., y], [396., y], INK, w, 1.)
                }
                self.line([254., 444.], [254., 566.], INK, 0.22, 0.55);
                self.line([24., 570.], [396., 570.], INK, 0.24, 0.6);
                let imprint = if r.lang() == "en" {
                    "FOLIO   V    /    STAR ATLAS"
                } else {
                    "FOLIO   V    /    星图典籍"
                };
                self.text([24., 28.], imprint, 5.2, INK, 'b', 0., 100., 0.7)?;
                self.text(
                    [210., 28.],
                    &coords.join("   "),
                    5.1,
                    secondary,
                    'm',
                    0.5,
                    120.,
                    0.15,
                )?;
                self.text(
                    [396., 28.],
                    &format!("{date}   {time}"),
                    5.1,
                    secondary,
                    'm',
                    1.,
                    117.,
                    0.,
                )?;
                for (radius, w) in [(158., 0.28), (161.2, 1.15), (166.6, 0.18)] {
                    self.ring(Disc(210., 236., radius), INK, w, 1.)
                }
                for j in 0..72 {
                    let t = j as f32 * TAU / 72.;
                    let main = j % 18 == 0;
                    self.line(
                        FOLIO.radial(t, 162.),
                        FOLIO.radial(
                            t,
                            if main {
                                171.
                            } else if j % 3 == 0 {
                                165.5
                            } else {
                                164.
                            },
                        ),
                        if main { ACCENT } else { INK },
                        if main { 0.44 } else { 0.18 },
                        1.,
                    );
                }
                self.directions(FOLIO, 178.)?;
                // Dash lengths in mm along the projected curve.
                let mut p = PathBuilder::new();
                let mut length = 0.;
                for pair in s.chart.equator.windows(2) {
                    let [a, b] = [FOLIO.point(pair[0]), FOLIO.point(pair[1])];
                    if length % 4.0 < 2.3 {
                        segment(&mut p, a, b)
                    }
                    length += (b[0] - a[0]).hypot(b[1] - a[1])
                }
                self.stroke(p, INK, 0.26, 0.55, 3);
                self.chart(FOLIO)?;
                self.moon(Disc(386., 457., 6.2), PAPER, INK, INK);
                self.ring(Disc(386., 457., 6.2), INK, 0.65, 1.);
                self.text(
                    [266., 455.],
                    &format!("{phase}   /   {:.1}%", s.fraction * 100.),
                    6.,
                    INK,
                    'b',
                    0.,
                    107.,
                    0.28,
                )?;
                self.text(
                    [266., 466.],
                    if r.lang() == "en" {
                        "ECLIPTIC"
                    } else {
                        "黄道   ECLIPTIC"
                    },
                    5.2,
                    ACCENT,
                    'm',
                    0.,
                    110.,
                    0.54,
                )?;
                self.text(
                    [266., 477.],
                    &format!("{}   {count}    ≤ 6.5 MAG", r.tr("恒星", "STARS")),
                    5.1,
                    secondary,
                    'm',
                    0.,
                    130.,
                    0.,
                )?;
                self.line([266., 489.], [396., 489.], INK, 0.22, 0.45);
            }
            5 => {
                self.stroke(
                    poly([[22., 24.], [398., 24.], [398., 570.], [22., 570.]]),
                    INK,
                    0.24,
                    0.25,
                    2,
                );
                self.ring(ORIENTAL, INK, 0.22, 1.);
                self.ring(Disc(186., 258., 150.4), INK, 0.95, 1.);
                self.directions(ORIENTAL, 160.)?;
                self.chart(ORIENTAL)?;
                self.line([38., 456.], [382., 456.], INK, 0.25, 0.5);
            }
            6 => {
                let (x, y) = self.extent();
                self.path(
                    poly([
                        [-x, 404.],
                        [420. + x, 404.],
                        [420. + x, 594. + y],
                        [-x, 594. + y],
                    ]),
                    Some(self.ink(TITLE, 1.)),
                    None,
                    0.,
                    1,
                );
                self.line([-x, 404.], [420. + x, 404.], ACCENT, 0.45, 1.);
                self.fill(Disc(210., 260., 178.2), TITLE);
                self.fill(HORIZON, INK);
                self.ring(HORIZON, ACCENT, 0.36, 1.);
                self.chart(HORIZON)?;
                self.text(
                    [392., 34.],
                    &format!("{date}    {time}"),
                    5.8,
                    TITLE,
                    'm',
                    1.,
                    175.,
                    0.,
                )?;
                self.text([28., 397.], &coords[0], 5.8, ACCENT, 'm', 0., 60., 0.)?;
                self.text([392., 397.], &coords[1], 5.8, ACCENT, 'm', 1., 60., 0.)?;
            }
            _ => {
                let (x, y) = self.extent();
                for radius in [198., 254., 320.] {
                    self.ring(Disc(236., 224., radius), GRID, 0.27, 0.22)
                }
                self.line([24., 24.], [24., 570.], GRID, 0.24, 0.48);
                self.line([-x, 412.], [420. + x, 412.], GRID, 0.24, 0.48);
                self.fill(MERIDIAN, INK);
                self.ring(MERIDIAN, GRID, 0.28, 0.9);
                self.chart(MERIDIAN)?;
                self.line([236., -y], [236., 594. + y], ACCENT, 0.28, 1.);
                self.fill(Disc(236., 68., 2.), ACCENT);
                self.text([30., 48.], "08", 23., ACCENT, 'H', 0., 60., 0.)?;
                self.text([30., 60.], "MERIDIAN", 5.2, GRID, 'm', 0., 78., 1.1)?;
                for (i, t) in [
                    &coords[0],
                    &coords[1],
                    &format!("UTC{}", offset(r.civil.offset_seconds)),
                ]
                .into_iter()
                .enumerate()
                {
                    self.text([31., 81. + 9. * i as f32], t, 5.15, TITLE, 'm', 0., 78., 0.)?
                }
                self.text(
                    [31., 430.],
                    &format!("{date}    /    {}", r.time()),
                    6.3,
                    ACCENT,
                    'm',
                    0.,
                    193.,
                    0.46,
                )?;
                self.text(
                    [246., 430.],
                    "OBSERVATION LOG",
                    5.7,
                    GRID,
                    'm',
                    0.,
                    150.,
                    0.75,
                )?;
                for (i, (label, value)) in [
                    ("STARS ≤ 6.5 MAG", count.to_string()),
                    ("MOON PHASE", format!("{:.1}%", s.fraction * 100.)),
                    ("SKY STATE", state.to_uppercase()),
                ]
                .into_iter()
                .enumerate()
                {
                    let y = 448. + i as f32 * 12.;
                    self.text([246., y], label, 5.4, TITLE, 'm', 0., 69., 0.)?;
                    self.text([318., y], &value, 5.4, TITLE, 'm', 0., 78., 0.)?;
                }
            }
        }
        Ok(())
    }
    fn extent(&self) -> (f32, f32) {
        (
            (self.d.x + self.d.b) / self.d.scale,
            (self.d.y + self.d.b) / self.d.scale,
        )
    }
    fn directions(&mut self, d: Disc, radius: f32) -> Result<()> {
        for (j, key) in ["N", "E", "S", "W"].into_iter().enumerate() {
            let t = PI * 0.5 * j as f32;
            let c = if j == 0 { ACCENT } else { INK };
            let [x, y] = d.radial(t, radius);
            let name = if self.d.idx == 5 {
                self.line(d.radial(t, 151.), d.radial(t, 155.), c, 0.35, 1.);
                if self.r.lang() == "en" {
                    key.into()
                } else {
                    LABELS.directions[key].clone()
                }
            } else {
                self.r.compass(key)
            };
            self.text([x, y + 2.], &name, 5.7, c, 'b', 0.5, 18., 0.22)?
        }
        Ok(())
    }
    #[allow(clippy::too_many_arguments)]
    fn words(
        &mut self,
        role: usize,
        text: &str,
        xy: [f32; 2],
        size: f32,
        width: f32,
        area: Option<(f32, f32)>,
        color: &str,
        align: f32,
    ) -> Result<()> {
        let style = if role == 3 {
            Style('i', "song")
        } else {
            Style::preset(self.d.idx, role, &self.r.payload.font_style)?
        };
        Label {
            x: xy[0],
            y: xy[1],
            size,
            width,
            area,
            color,
            style,
            text,
            align,
            track: 0.,
            rows: if area.is_some() { 3 } else { 1 },
            field: ["标题", "印刷地名", "寄语", "副标题"][role],
        }
        .draw(self.f, &mut self.page, self.d)
    }
    pub(super) fn modern_words(&mut self) -> Result<()> {
        let r = self.r;
        let p = &r.payload;
        let place = &p.event.place;
        let msg = &p.message;
        let heading = if p.heading.is_empty() {
            place
        } else {
            &p.heading
        };
        let (main, sub) = if !r.subtitle.is_empty() {
            (heading.as_str(), r.subtitle.as_str())
        } else {
            heading
                .split_once(" · ")
                .filter(|(a, b)| !a.is_empty() && !b.is_empty() && b.chars().count() <= 24)
                .unwrap_or((heading, ""))
        };
        match self.d.idx {
            4 => {
                self.words(1, place, [24., 455.], 7.2, 218., None, ACCENT, 0.)?;
                self.words(
                    0,
                    main,
                    [24., 0.],
                    38.,
                    218.,
                    Some((468., if sub.is_empty() { 553. } else { 516. })),
                    TITLE,
                    0.,
                )?;
                self.words(3, sub, [24., 544.], 29., 218., None, INK, 0.)?;
                self.words(2, msg, [266., 0.], 10.4, 130., Some((499., 552.)), INK, 0.)
            }
            5 => {
                let upright = vertical(main, r.lang());
                let stamp = format!(
                    "{}    {} UTC{}    /    {}",
                    r.civil.local.format("%Y.%m.%d"),
                    r.time(),
                    offset(r.civil.offset_seconds),
                    r.coords().join("    ")
                );
                if upright {
                    for (i, ch) in main.chars().enumerate() {
                        let y = 88. + i as f32 * 36.;
                        self.words(
                            0,
                            &ch.to_string(),
                            [368., y],
                            28.,
                            28.,
                            Some((y - 26., y + 3.)),
                            TITLE,
                            0.5,
                        )?
                    }
                    let y = 88. + (main.chars().count() - 1) as f32 * 36. + 27.;
                    self.path(
                        poly([
                            [360.5, y - 7.5],
                            [375.5, y - 7.5],
                            [375.5, y + 7.5],
                            [360.5, y + 7.5],
                        ]),
                        Some(self.ink(ACCENT, 1.)),
                        None,
                        0.,
                        20,
                    );
                    for (i, ch) in ["星", "纪"].iter().enumerate() {
                        self.text(
                            [368., y - 0.6 + 6.2 * i as f32],
                            ch,
                            5.5,
                            "@2",
                            'B',
                            0.5,
                            9.,
                            0.,
                        )?
                    }
                    let inscription = format!(
                        "{}年{}月{}日{}",
                        r.civil
                            .local
                            .year()
                            .to_string()
                            .chars()
                            .map(
                                |c| ['〇', '一', '二', '三', '四', '五', '六', '七', '八', '九']
                                    [c.to_digit(10).unwrap() as usize]
                            )
                            .collect::<String>(),
                        numeral(r.civil.local.month()),
                        numeral(r.civil.local.day()),
                        self.s.moon
                    );
                    for (i, ch) in inscription.chars().enumerate() {
                        self.text(
                            [338., 89. + 10. * i as f32],
                            &ch.to_string(),
                            7.2,
                            if self.d.colors == self.d.original {
                                GRID
                            } else {
                                INK
                            },
                            'b',
                            0.5,
                            8.,
                            0.,
                        )?
                    }
                    self.words(
                        3,
                        if sub.is_empty() { place } else { sub },
                        [38., 500.],
                        29.,
                        344.,
                        None,
                        INK,
                        0.,
                    )?;
                } else {
                    self.words(
                        0,
                        heading,
                        [38., 0.],
                        30.,
                        344.,
                        Some((461., 508.)),
                        TITLE,
                        0.,
                    )?;
                    if !r.subtitle.is_empty() {
                        self.words(3, &r.subtitle, [38., 519.], 9., 344., None, INK, 0.)?
                    }
                }
                self.words(
                    2,
                    msg,
                    [38., 0.],
                    10.,
                    344.,
                    Some((
                        if !upright && !r.subtitle.is_empty() {
                            522.
                        } else {
                            511.
                        },
                        543.,
                    )),
                    INK,
                    0.,
                )?;
                self.words(
                    1,
                    &format!("{place}    /    {stamp}"),
                    [38., 556.],
                    5.8,
                    344.,
                    None,
                    INK,
                    0.,
                )
            }
            6 => {
                self.words(1, place, [28., 34.], 7.8, 185., None, TITLE, 0.)?;
                self.words(
                    0,
                    heading,
                    [210., 500.],
                    35.,
                    362.,
                    Some((464., 510.)),
                    PAPER,
                    0.5,
                )?;
                self.words(
                    2,
                    msg,
                    [210., 540.],
                    11.,
                    360.,
                    Some((520., 552.)),
                    PAPER,
                    0.5,
                )
            }
            _ => {
                self.words(
                    0,
                    main,
                    [30., 0.],
                    34.,
                    194.,
                    Some((443., if sub.is_empty() { 525. } else { 482. })),
                    TITLE,
                    0.,
                )?;
                self.words(0, sub, [30., 0.], 29., 194., Some((484., 519.)), TITLE, 0.)?;
                self.words(1, place, [30., 542.], 8., 194., None, GRID, 0.)?;
                self.words(2, msg, [246., 0.], 10., 150., Some((504., 550.)), TITLE, 0.)
            }
        }
    }
}
fn numeral(n: u32) -> String {
    let digits = ["", "一", "二", "三", "四", "五", "六", "七", "八", "九"];
    if n < 10 {
        return digits[n as usize].into();
    }
    format!(
        "{}十{}",
        if n < 20 { "" } else { digits[n as usize / 10] },
        digits[n as usize % 10]
    )
}

#[test]
fn title_modes() {
    assert!(vertical("同一片星空", "both"));
    assert!(vertical("一二三四五六七八", "zh"));
    assert!(!vertical("一二三四五六七八九", "zh"));
    assert!(!vertical("同一片星空", "en"));
    assert!(!vertical("One Sky", "both"));
}
