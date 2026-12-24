// A2 trim coordinates, in millimetres. Text positions are ink anchors.
use super::*;
use super::{font::Style, layout::Label, notes::LABELS};
use std::f32::consts::{PI, TAU};
mod editions;
mod legacy;
pub(super) struct Artwork {
    pub page: Page,
    pub words: usize,
    pub plates: Vec<Value>,
}
struct Canvas<'a> {
    d: &'a Design,
    r: &'a Request,
    s: &'a Sky,
    f: &'a mut Fonts,
    page: Page,
    textures: &'a mut pixels::Textures,
    plates: Vec<Value>,
}
#[derive(Clone, Copy)]
struct Disc(f32, f32, f32);
impl Disc {
    fn point(self, [u, v]: [f64; 2]) -> [f32; 2] {
        [self.0 + self.2 * u as f32, self.1 + self.2 * v as f32]
    }
    fn radial(self, a: f32, r: f32) -> [f32; 2] {
        [self.0 - r * a.sin(), self.1 - r * a.cos()]
    }
}
#[derive(Clone, Copy, serde::Serialize)]
struct Bounds(f32, f32, f32, f32);
impl Bounds {
    fn inside(self, Disc(x, y, r): Disc) -> bool {
        let Self(l, b, t, h) = self;
        (x - l)
            .abs()
            .max((x - b).abs())
            .hypot((y - t).abs().max((y - h).abs()))
            <= r - 2.
    }
    fn clear(self, rects: &[Self], pad: f32) -> bool {
        let Self(l, r, t, b) = self;
        !rects
            .iter()
            .any(|&Self(a, c, d, e)| l < c + pad && r > a - pad && t < e + pad && b > d - pad)
    }
}
pub(super) fn build(
    d: &Design,
    r: &Request,
    s: &Sky,
    f: &mut Fonts,
    textures: &mut pixels::Textures,
    png: bool,
) -> Result<Artwork> {
    let mut c = Canvas {
        d,
        r,
        s,
        f,
        page: Vec::with_capacity(s.chart.stars.len() + 120),
        textures,
        plates: vec![],
    };
    if d.idx < 4 {
        c.legacy(png)?
    } else {
        c.modern()?
    }
    let start = c.page.len();
    if d.idx < 4 {
        layout::lettering(c.f, &mut c.page, d, &r.payload)?
    } else {
        c.modern_words()?
    }
    Ok(Artwork {
        words: c.page.len() - start,
        page: c.page,
        plates: c.plates,
    })
}
fn segment(p: &mut PathBuilder, [x, y]: [f32; 2], [u, v]: [f32; 2]) {
    p.move_to(x, y);
    p.line_to(u, v)
}
fn circle(x: f32, y: f32, r: f32) -> PathBuilder {
    let mut p = PathBuilder::new();
    let k = 0.5522848 * r;
    p.move_to(x + r, y);
    p.cubic_to(x + r, y + k, x + k, y + r, x, y + r);
    p.cubic_to(x - k, y + r, x - r, y + k, x - r, y);
    p.cubic_to(x - r, y - k, x - k, y - r, x, y - r);
    p.cubic_to(x + k, y - r, x + r, y - k, x + r, y);
    p.close();
    p
}
fn poly(points: impl IntoIterator<Item = [f32; 2]>) -> PathBuilder {
    let mut p = PathBuilder::new();
    for (i, [x, y]) in points.into_iter().enumerate() {
        if i == 0 {
            p.move_to(x, y)
        } else {
            p.line_to(x, y)
        }
    }
    p.close();
    p
}
impl Canvas<'_> {
    fn ink(&self, code: &str, alpha: f32) -> Ink {
        self.d
            .brush((code.into(), alpha), 0., true)
            .expect("validated color")
    }
    fn path(&mut self, p: PathBuilder, fill: Option<Ink>, edge: Option<Ink>, w: f32, z: u8) {
        if let Some(mut path) = p.finish() {
            let y = path.points()[0].y;
            let dy = self.d.dy(y, z == 8 && y > 450.);
            if dy != 0. {
                path = path
                    .transform(tiny_skia::Transform::from_translate(0., dy))
                    .unwrap()
            }
            let width = if edge.is_some() && !self.d.preview {
                w.max(0.115 / self.d.scale)
            } else {
                w
            };
            self.page.push(Item::Path(path, fill, edge, width, z))
        }
    }
    fn stroke(&mut self, p: PathBuilder, c: &str, w: f32, a: f32, z: u8) {
        self.path(p, None, Some(self.ink(c, a)), w, z)
    }
    fn line(&mut self, a: [f32; 2], b: [f32; 2], color: &str, w: f32, alpha: f32) {
        let mut p = PathBuilder::new();
        segment(&mut p, a, b);
        self.stroke(p, color, w, alpha, 8)
    }
    fn ring(&mut self, Disc(x, y, r): Disc, c: &str, w: f32, a: f32) {
        self.stroke(circle(x, y, r), c, w, a, 2)
    }
    fn fill(&mut self, disc: Disc, c: &str) {
        self.path(
            circle(disc.0, disc.1, disc.2),
            Some(self.ink(c, 1.)),
            None,
            0.,
            2,
        )
    }
    fn dot(&mut self, [x, y]: [f32; 2], r: f32, ink: Ink) {
        self.page.push(Item::Dot(
            x,
            y,
            if self.d.preview {
                r
            } else {
                r.max(0.09 / self.d.scale)
            },
            ink,
        ))
    }
    fn width(&mut self, s: &str, size: f32, font: char) -> Result<f32> {
        if s.trim().is_empty() {
            return Ok(0.);
        }
        Ok(self
            .f
            .outline(s, Style(font, "song"))?
            .compute_tight_bounds()
            .context("label")?
            .width()
            * size)
    }
    #[allow(clippy::too_many_arguments)]
    fn text(
        &mut self,
        xy: [f32; 2],
        text: &str,
        size: f32,
        color: &str,
        font: char,
        align: f32,
        width: f32,
        track: f32,
    ) -> Result<()> {
        Label {
            x: xy[0],
            y: xy[1],
            text,
            size,
            color,
            style: Style(font, "song"),
            align,
            width,
            track,
            rows: 1,
            area: None,
            field: "标注",
        }
        .draw(self.f, &mut self.page, self.d)
    }
    fn moon(&mut self, d: Disc, lit: &str, shade: &str, edge: &str) {
        self.fill(d, shade);
        self.path(
            poly(self.s.lunar_shape.iter().map(|p| d.point(*p))),
            Some(self.ink(lit, 1.)),
            None,
            0.,
            12,
        );
        self.ring(d, edge, 0.28, 1.);
    }
    fn ecliptic(&mut self, d: Disc, c: &str, w: f32) {
        let mut path = PathBuilder::new();
        let mut drawing = false;
        for p in &self.s.chart.ecliptic {
            if p.alt >= 0. {
                let [x, y] = d.point(p.xy);
                if drawing {
                    path.line_to(x, y)
                } else {
                    path.move_to(x, y)
                }
            }
            drawing = p.alt >= 0.;
        }
        self.stroke(path, c, w, 1., 5)
    }
    fn chart(&mut self, d: Disc) -> Result<()> {
        let k = self.d.idx;
        let fg = [
            "#fff2ca", "#fff9e8", "#fffaea", "#ebfff9", "@1", "@1", "@2", "@2",
        ][k];
        let lines = [
            "#e9d5ab", "#fff7ed", "#c6ebff", "#a0dad5", "@1", "@1", "@5", "@5",
        ][k];
        if k != 2 && self.r.enabled("lines") {
            let mut p = PathBuilder::new();
            for [a, b] in &self.s.chart.segments {
                segment(&mut p, d.point(*a), d.point(*b))
            }
            self.stroke(
                p,
                lines,
                if k < 4 { 0.21 } else { 0.18 },
                [0.43, 0.28, 0., 0.65, 0.24, 0.23, 0.46, 0.53][k],
                4,
            )
        }
        if (3..=5).contains(&k) {
            self.ecliptic(
                d,
                if k == 3 { "#ffb360" } else { "@4" },
                if k == 3 { 0.53 } else { 0.5 },
            )
        }
        // v1.9 quantized scatter geometry and opacity to three decimals.
        // Round only after projection, before converting to the canvas' f32.
        let quantize = |v: f64| {
            if k < 4 {
                ((v * 1000.).round_ties_even() / 1000.) as f32
            } else {
                v as f32
            }
        };
        let stars: Vec<_> = self
            .s
            .chart
            .stars
            .iter()
            .map(|star| {
                let b = ((6.6 - star.mag) / 7.).clamp(0., 1.);
                let diameter = if k < 4 {
                    [0.44, 0.49, 0.4, 0.38][k] + [2.8, 4., 2.65, 2.25][k] * b.powf(2.55)
                } else {
                    0.44 + 2.85 * b.powf(2.25)
                };
                let a = ([0.57, 0.6, 0.53, 0.55, 0.68, 0.68, 0.6, 0.6][k] + 1.1 * b).min(1.);
                let [u, v] = star.point.xy;
                let pos = [
                    quantize(d.0 as f64 + u * d.2 as f64),
                    quantize(d.1 as f64 + v * d.2 as f64),
                ];
                (pos, star.mag, diameter, quantize(a))
            })
            .collect();
        // v1.9 zipped each single-colour scatter against one face colour,
        // yielding one halo per pass. Preserve that visible output.
        let halo = |limit| {
            stars
                .iter()
                .filter(|v| v.1 < limit)
                .max_by(|a, b| a.1.total_cmp(&b.1))
        };
        if k == 2 {
            for (scale, a) in [
                (7., 0.018),
                (5., 0.03),
                (3.8, 0.065),
                (2.7, 0.11),
                (1.9, 0.25),
            ] {
                let ink = self.ink("#ffe4b5", a);
                if let Some(&(p, _, size, _)) = halo(2.8) {
                    self.dot(p, quantize(size * scale * 0.5), ink)
                }
            }
        }
        if matches!(k, 0 | 4 | 5) {
            let ink = self.ink(if k == 0 { "#12382d" } else { "@2" }, 1.);
            if k == 0 {
                if let Some(&(p, _, size, _)) = halo(2.5) {
                    self.dot(p, quantize(size * 0.5 + 0.4), ink)
                }
            } else {
                for &(p, m, size, _) in &stars {
                    if m < 2.5 {
                        self.dot(p, quantize(size * 0.5 + 0.7), ink)
                    }
                }
            }
        }
        let mut ink = self.ink(fg, 1.);
        for &(p, _, size, a) in &stars {
            ink.1 = a;
            self.dot(p, quantize(size * 0.5), ink)
        }
        for &([x, y], m, size, _) in &stars {
            if k == 3 || m >= 1.7 || (k < 4 && k != 1 && m >= 1.1) {
                continue;
            }
            let length = size as f32 * [1.35, 2.45, 1.88, 1., 1.8, 1.8, 1.6, 1.6][k];
            let n = if k < 4 { 16 } else { 8 };
            let p = poly((0..n).map(|j| {
                let a = TAU * j as f32 / n as f32;
                let l = length
                    * if j % 2 == 1 {
                        0.115
                    } else if k < 4 && j % 4 != 0 {
                        0.43
                    } else {
                        1.
                    };
                [x + l * a.cos(), y + l * a.sin()]
            }));
            self.path(p, Some(self.ink(fg, 1.)), None, 0., 9)
        }
        let co = [
            "#f3d192", "#fff7e4", "#ffdc99", "#ffb15e", "@4", "@4", "@4", "@4",
        ][k];
        let mut boxes = vec![];
        for n in self.r.bodies(self.s) {
            let [x, y] = d.point(self.s.visible[n]);
            match n {
                "Moon" => {
                    let disc = Disc(x, y, 4.8);
                    if k < 4 {
                        self.moon(disc, fg, "#132334", fg)
                    } else if k < 6 {
                        self.moon(disc, "@2", "@1", "@4")
                    } else {
                        self.moon(disc, fg, "@1", fg)
                    }
                    boxes.push(Bounds(x - 5., x + 5., y - 5., y + 5.))
                }
                "Sun" => {
                    self.fill(Disc(x, y, 2.4), co);
                    for j in 0..12 {
                        let a = j as f32 * PI / 6.;
                        self.line(
                            [x + 3. * a.cos(), y + 3. * a.sin()],
                            [x + 4. * a.cos(), y + 4. * a.sin()],
                            co,
                            0.36,
                            1.,
                        )
                    }
                    boxes.push(Bounds(x - 4., x + 4., y - 4., y + 4.))
                }
                _ => {
                    self.fill(Disc(x, y, if n == "Jupiter" { 1.65 } else { 1.1 }), co);
                    if k != 2 {
                        self.ring(Disc(x, y, 2.6), co, 0.24, 1.)
                    }
                }
            }
            if k == 3 && self.r.enabled("labels") {
                self.identify(
                    d,
                    &mut boxes,
                    [x, y],
                    &self.r.tr(&LABELS.objects[n], &n.to_uppercase()),
                    co,
                    true,
                )?
            }
        }
        if k == 3 && self.r.enabled("labels") {
            for (hip, name) in &LABELS.bright {
                if let Some(v) = self
                    .s
                    .chart
                    .stars
                    .iter()
                    .find(|v| v.hip == *hip && v.mag <= 1.28)
                {
                    self.identify(
                        d,
                        &mut boxes,
                        d.point(v.point.xy),
                        &self.r.tr(&LABELS.objects[name], name),
                        fg,
                        false,
                    )?
                }
            }
        }
        Ok(())
    }
    fn identify(
        &mut self,
        d: Disc,
        boxes: &mut Vec<Bounds>,
        [x, y]: [f32; 2],
        name: &str,
        c: &str,
        body: bool,
    ) -> Result<()> {
        let (font, size) = if body { ('m', 3.7) } else { ('h', 4.25) };
        let w = self.width(name, size, font)?;
        for dx in [3., -3. - w] {
            for dy in [-2., size + 3., -8., size + 9.] {
                let rect = Bounds(x + dx, x + dx + w, y + dy - size, y + dy);
                if rect.inside(d) && rect.clear(boxes, 1.) {
                    boxes.push(rect);
                    return self.text([x + dx, y + dy], name, size, c, font, 0., w, 0.);
                }
            }
        }
        Ok(())
    }
}
