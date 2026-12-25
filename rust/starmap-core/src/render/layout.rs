use super::font::{Fonts, Style};
use super::*;
use tiny_skia::{Path, PathBuilder, Transform};

#[derive(Deserialize)]
pub struct Event {
    pub place: String,
}
#[derive(Deserialize)]
pub struct Payload {
    pub event: Event,
    pub heading: String,
    pub message: String,
    pub language: String,
    pub font_style: String,
}
pub fn message(raw: &str) -> Result<String> {
    let normalized = raw.replace("\r\n", "\n").replace('\r', "\n");
    ensure!(
        normalized.chars().count() <= 160,
        "寄语最多 160 字（含换行）"
    );
    ensure!(normalized.split('\n').count() <= 3, "寄语最多 3 行");
    Ok(if normalized.contains('\n') {
        normalized
    } else {
        normalized.trim().to_owned()
    })
}
fn balanced_lines(f: &mut Fonts, text: &str, s: Style, count: usize) -> Result<Vec<String>> {
    let chars: Vec<_> = text.chars().collect();
    let mut pos = vec![0.];
    for &ch in &chars {
        pos.push(pos.last().unwrap() + f.advance(ch, s)?)
    }
    let mut start = 0;
    let mut lines = vec![];
    for remaining in (2..=count).rev() {
        let target = (pos[chars.len()] - pos[start]) / remaining as f32;
        let cost = |i: usize| {
            let (left, right) = (chars[i - 1], chars[i]);
            let penalty = if "。，、；：！？）】”.,!?;:".contains(right) || "（【“".contains(left)
            {
                1.
            } else if "，、；。！？".contains(left) {
                // Prefer a natural pause up to about one ideograph from centre.
                -0.13
            } else if left.is_ascii_alphanumeric() && right.is_ascii_alphanumeric() {
                0.2
            } else {
                0.
            };
            (pos[i] - pos[start] - target).abs() + penalty * target
        };
        let end = (start + 1..=chars.len() + 1 - remaining)
            .min_by(|&a, &b| cost(a).total_cmp(&cost(b)))
            .context("行数")?;
        lines.push(chars[start..end].iter().collect());
        start = end
    }
    lines.push(chars[start..].iter().collect());
    Ok(lines)
}
fn tracked(f: &mut Fonts, text: &str, s: Style, size: f32) -> Result<Vec<(Option<Path>, f32)>> {
    text.chars()
        .map(|c| {
            if c.is_whitespace() {
                return Ok((None, size * if c == '　' { 1. } else { 0.34 }));
            }
            let p = f.outline(&c.to_string(), s)?;
            let w = p.compute_tight_bounds().context("墨水宽度")?.width() * size;
            Ok((Some(p), w))
        })
        .collect()
}
pub(super) struct Label<'a> {
    pub(super) text: &'a str,
    pub(super) style: Style,
    pub(super) x: f32,
    pub(super) y: f32,
    pub(super) align: f32,
    pub(super) size: f32,
    pub(super) width: f32,
    pub(super) rows: usize,
    pub(super) track: f32,
    pub(super) area: Option<(f32, f32)>,
    pub(super) color: &'a str,
    pub(super) field: &'a str,
}
struct Fit {
    lines: Vec<String>,
    size: f32,
    gap: f32,
}
impl Label<'_> {
    fn fit(&self, f: &mut Fonts) -> Result<Fit> {
        let manual = self.text.contains('\n');
        let n = self.text.chars().count();
        if !manual && self.track > 0. {
            let ink: f32 = tracked(f, self.text, self.style, self.size)?
                .iter()
                .map(|a| a.1)
                .sum();
            let gap = self
                .track
                .min((self.width - ink) / (n.saturating_sub(1).max(1) as f32));
            if gap > 0. {
                return Ok(Fit {
                    lines: vec![self.text.into()],
                    size: self.size,
                    gap,
                });
            }
        }
        let mut best: Option<Fit> = None;
        for count in 1..=self.rows.min(n) {
            let lines = if manual {
                self.text.split('\n').map(String::from).collect::<Vec<_>>()
            } else if count == 1 {
                vec![self.text.to_string()]
            } else {
                balanced_lines(f, self.text, self.style, count)?
            };
            ensure!(lines.len() <= 3, "最多 3 行");
            if !manual && lines.iter().any(|l| l.trim().is_empty()) {
                continue;
            }
            let (mut w, mut h) = (0.01_f32, 0_f32);
            for line in lines.iter().filter(|l| !l.trim().is_empty()) {
                let b = f
                    .outline(line, self.style)?
                    .compute_tight_bounds()
                    .context("墨水范围")?;
                w = w.max(b.width());
                h = h.max(b.height())
            }
            let mut size = self.size.min(self.width / w);
            if self.area.is_some() || lines.len() > 1 {
                size = size.min(
                    self.area.map_or(32., |(a, b)| b - a) / (h + 1.3 * (lines.len() - 1) as f32),
                );
            }
            if best.as_ref().is_none_or(|old| size > old.size) {
                best = Some(Fit {
                    lines,
                    size,
                    gap: 0.,
                })
            }
            if manual || size >= self.size.min(8.5) {
                break;
            }
        }
        best.context("无可用排版")
    }
    pub(super) fn draw(&self, f: &mut Fonts, page: &mut Page, d: &Design) -> Result<()> {
        if self.text.trim().is_empty() {
            return Ok(());
        }
        let Fit { lines, size, gap } = self.fit(f)?;
        let user = matches!(self.field, "标题" | "印刷地名" | "寄语" | "副标题");
        if user {
            let min = 8. / (size * PT);
            let entry = f.minimum.entry(self.field.to_string()).or_default();
            *entry = entry.max(min);
        }
        ensure!(
            d.preview || (!user && self.field != "解读文字") || size * d.scale * PT >= 8.,
            "{}在此尺寸下小于 8 pt，请缩短文字或选择更大尺寸",
            self.field
        );
        let center = self.area.is_some() || lines.len() > 1;
        let mut y = if center {
            self.area
                .map_or(self.y - self.size * 0.34, |(a, b)| (a + b) * 0.5)
                - (lines.len() - 1) as f32 * size * 0.65
        } else {
            self.y
        };
        for line in lines {
            if !line.trim().is_empty() {
                let path = if gap > 0. {
                    let mut b = PathBuilder::new();
                    let mut cursor = 0.;
                    for (glyph, w) in tracked(f, &line, self.style, size)? {
                        if let Some(p) = glyph {
                            let dx = cursor - p.compute_tight_bounds().context("字距")?.left();
                            b.push_path(
                                &p.transform(Transform::from_translate(dx, 0.))
                                    .context("字距")?,
                            );
                        }
                        cursor += (w + gap) / size;
                    }
                    b.finish().context("字距")?
                } else {
                    f.outline(&line, self.style)?
                };
                let bounds = path.compute_tight_bounds().context("文字边界")?;
                let x = self.x - size * (bounds.left() + self.align * bounds.width());
                let baseline = if center {
                    y - size * (bounds.top() + bounds.bottom()) * 0.5
                } else {
                    y
                };
                let t = Transform::from_row(size, 0., 0., size, x, baseline);
                let path = path.transform(t).context("排版坐标")?;
                let notes = self.field == "解读文字";
                let low = path.points()[0].y;
                let dy = if notes { 0. } else { d.dy(low, true) };
                let ink = if notes {
                    Ink::solid(self.color)?
                } else {
                    d.brush((self.color.into(), 1.), low, false)?
                };
                let path = path
                    .transform(Transform::from_translate(0., dy))
                    .context("文字偏移")?;
                d.check_trim(&path)?;
                page.push(Item::Path(path, Some(ink), None, 0., 20));
            }
            y += 1.3 * size;
        }
        Ok(())
    }
}
pub fn lettering(f: &mut Fonts, page: &mut Page, d: &Design, p: &Payload) -> Result<()> {
    let msg = message(&p.message)?;
    let place = &p.event.place;
    let heading = p.heading.trim();
    ensure!(
        place.chars().count() <= 120 && heading.chars().count() <= 80,
        "地名最多 120 字，标题最多 80 字"
    );
    let choose = |zh: &str, en: &str| match p.language.as_str() {
        "both" => format!("{zh} · {en}"),
        "zh" => zh.into(),
        _ => en.into(),
    };
    let mut title = if heading.is_empty() {
        if d.idx == 2 {
            choose("同一片星空", "Under One Sky")
        } else {
            place.clone()
        }
    } else {
        heading.into()
    };
    let mut location = place.clone();
    if d.idx == 2 && p.language == "classic" {
        location = location.to_uppercase()
    }
    if d.idx == 3 && p.language == "classic" {
        title = title.to_uppercase()
    }
    if title.to_lowercase() == place.to_lowercase() {
        if d.idx == 1 {
            location = choose("天文星图", "CELESTIAL ATLAS")
        }
        if d.idx == 3 {
            location = choose("星图", "STAR ATLAS")
        }
    }
    let mut put =
        |role: usize, text: &str, x, y, size, color: &str, width, align, track, rows, area| {
            Label {
                text,
                x,
                y,
                size,
                color,
                width,
                align,
                track,
                rows,
                area,
                style: Style::preset(d.idx, role, &p.font_style)?,
                field: match role {
                    0 if !heading.is_empty() => "标题",
                    2 => "寄语",
                    _ => "印刷地名",
                },
            }
            .draw(f, page, d)
        };
    match d.idx {
        0 => {
            put(
                1, &location, 19., 38., 6.8, "#183a30", 280., 0., 2., 1, None,
            )?;
            put(
                0,
                &title,
                210.,
                0.,
                84.,
                "#162e24",
                289.,
                0.5,
                0.,
                3,
                Some((450., 520.)),
            )?;
            put(2, &msg, 210., 543., 11.2, "#183a30", 380., 0.5, 0., 3, None)
        }
        1 => {
            put(
                0,
                &title,
                210.,
                0.,
                84.,
                "#ce331e",
                379.,
                0.5,
                0.,
                3,
                Some((18., 103.)),
            )?;
            put(
                1, &location, 19., 119., 15., "#24201b", 280., 0., 0., 1, None,
            )?;
            put(2, &msg, 19., 567., 11.6, "#24201b", 284., 0., 0., 3, None)
        }
        2 => {
            put(
                1, &location, 210., 33., 8.5, "#f6d7a1", 380., 0.5, 0., 1, None,
            )?;
            put(
                0,
                &title,
                210.,
                0.,
                84.,
                "#f6d7a1",
                343.,
                0.5,
                0.,
                3,
                Some((447., 507.)),
            )?;
            put(2, &msg, 210., 533., 10.7, "#ffefd9", 380., 0.5, 0., 3, None)
        }
        _ => {
            put(0, &title, 20., 32., 17., "#e0f4e7", 280., 0., 0., 1, None)?;
            put(
                1, &location, 21., 48., 7.2, "#e0f4e7", 280., 0., 0., 1, None,
            )?;
            put(2, &msg, 210., 566., 10.5, "#e0f4e7", 380., 0.5, 0., 3, None)
        }
    }
}
#[derive(Deserialize)]
struct Legend {
    label: String,
    fill: String,
    stroke: String,
}
type Group = (String, Vec<(String, String)>);
#[derive(Default, Deserialize)]
pub struct Notes {
    title: String,
    page: String,
    stamp: String,
    axes: String,
    groups: Vec<Group>,
    key: String,
    legend: Vec<Legend>,
    guidance: Vec<String>,
}
pub fn notes(f: &mut Fonts, d: &Design, n: &Notes) -> Result<Page> {
    let mut page = vec![];
    let ink = "#163d35";
    let accent = "#87572c";
    let mut label = |page: &mut Page, text: &str, y, size, x, align, width, color: &str| {
        Label {
            text,
            y,
            size,
            x,
            align,
            width,
            color,
            style: Style('h', "song"),
            rows: 1,
            track: 0.,
            area: None,
            field: "解读文字",
        }
        .draw(f, page, d)
    };
    for y in [81., 317., 476.] {
        let mut b = PathBuilder::new();
        b.move_to(32., y);
        b.line_to(388., y);
        page.push(Item::Path(
            b.finish().unwrap(),
            None,
            Some(Ink::solid(accent)?),
            0.45,
            8,
        ));
    }
    label(&mut page, &n.title, 49., 18., 32., 0., 280., ink)?;
    label(&mut page, &n.page, 48., 7., 388., 1., 356., accent)?;
    label(&mut page, &n.stamp, 69., 8., 32., 0., 356., ink)?;
    label(&mut page, &n.axes, 100., 7., 388., 1., 356., accent)?;
    let mut y = 100.;
    for (title, rows) in &n.groups {
        label(&mut page, title, y, 9., 32., 0., 356., accent)?;
        for (name, value) in rows {
            y += 15.;
            label(
                &mut page,
                name,
                y,
                8.,
                32.,
                0.,
                if value.is_empty() { 356. } else { 245. },
                ink,
            )?;
            label(&mut page, value, y, 8., 388., 1., 105., ink)?;
        }
        y += 23.;
    }
    label(&mut page, &n.key, 339., 10., 32., 0., 356., accent)?;
    for (i, l) in n.legend.iter().enumerate() {
        let y = 358. + 14. * i as f32;
        label(&mut page, &l.label, y, 7.6, 48., 0., 340., ink)?;
        let rect = tiny_skia::Rect::from_xywh(32., y - 8., 11., 11.).unwrap();
        page.push(Item::Path(
            PathBuilder::from_rect(rect),
            Some(Ink::solid(ink)?),
            None,
            0.,
            2,
        ));
        let icon = Ink::solid("#fff5d9")?;
        for (cmd, a, b) in [(&l.fill, Some(icon), None), (&l.stroke, None, Some(icon))] {
            if !cmd.is_empty() {
                let p = parse_path(cmd)?
                    .transform(Transform::from_translate(32.5, y - 7.5))
                    .context("图例")?;
                page.push(Item::Path(p, a, b, 0.55, 2))
            }
        }
    }
    for (i, line) in n.guidance.iter().enumerate() {
        let y = if n.guidance.len() > 4 {
            496. + 13. * i as f32
        } else {
            499. + 15. * i as f32
        };
        label(&mut page, line, y, 7.4, 32., 0., 356., ink)?;
    }
    Ok(page)
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Scene {
        payload: Payload,
        reading: Notes,
    }
    fn fixture() -> Result<(Job, Table, Scene)> {
        Ok((
            serde_json::from_str(include_str!("../../golden/original-job.json"))?,
            serde_json::from_str(DESIGN)?,
            Scene {
                payload: Payload {
                    event: Event {
                        place: "Sydney".into(),
                    },
                    heading: "One Sky".into(),
                    message: String::new(),
                    language: "classic".into(),
                    font_style: "default".into(),
                },
                reading: Notes::default(),
            },
        ))
    }
    #[test]
    fn manual_lines_and_length() -> Result<()> {
        assert_eq!(message("一\r\n二\r三")?, "一\n二\n三");
        assert_eq!(message("一\n\n三")?, "一\n\n三");
        assert!(message("1\n2\n3\n4").is_err());
        assert!(message(&("星".repeat(159) + "\r\n")).is_ok());
        assert!(message(&("星".repeat(160) + "\n")).is_err());
        Ok(())
    }
    #[test]
    fn prefer_chinese_pause_near_midpoint() -> Result<()> {
        let mut fonts = Fonts::new()?;
        let style = Style::preset(4, 2, "default")?;
        for mark in "，、；。！？".chars() {
            let first = format!("愿你每次抬头{mark}");
            let second = "都能找到回家的星光。";
            assert_eq!(
                balanced_lines(&mut fonts, &format!("{first}{second}"), style, 2)?,
                [first, second.to_owned()]
            );
        }
        assert_ne!(
            balanced_lines(&mut fonts, "愿，所有星星都能照亮你的归途。", style, 2)?[0],
            "愿，"
        );
        Ok(())
    }
    #[test]
    fn presets_balancing_and_box() -> Result<()> {
        let (job, table, _) = fixture()?;
        let d = Design::new(&job, &table)?;
        let mut f = Fonts::new()?;
        let long = "当你抬头仰望星空，愿你看见 Southern Cross 和漫天银河。无论相隔多远，Sydney 的夜空都记得我们曾经一起数过的星星。";
        for name in ["default", "classic_serif", "calligraphy", "modern_sans"] {
            let style = Style::preset(2, 2, name)?;
            let mut l = Label {
                style,
                text: long,
                x: 210.,
                y: 533.,
                align: 0.5,
                size: 10.7,
                width: 250.,
                rows: 3,
                area: Some((516., 548.)),
                track: 0.,
                color: "#ffefd9",
                field: "寄语",
            };
            let fit = l.fit(&mut f)?;
            assert!((2..=3).contains(&fit.lines.len()));
            let three = Label {
                text: &"星".repeat(75),
                ..l
            }
            .fit(&mut f)?;
            assert_eq!(three.lines.len(), 3);
            assert_eq!(fit.lines.concat(), long);
            for line in &fit.lines {
                assert!(!line.starts_with(['。', '，', '！', '？']));
                assert!(
                    f.outline(line, style)?
                        .compute_tight_bounds()
                        .unwrap()
                        .width()
                        * fit.size
                        <= 250.001
                );
            }
            for word in ["Southern", "Cross", "Sydney"] {
                assert!(fit.lines.iter().any(|line| line.contains(word)))
            }
            let mut page = vec![];
            l.draw(&mut f, &mut page, &d)?;
            for item in page {
                let Item::Path(p, ..) = item else {
                    unreachable!()
                };
                let b = p.compute_tight_bounds().unwrap();
                assert!(b.top() >= 515.999 && b.bottom() <= 548.001);
            }
            for input in ["夜空\n照亮\n归途", "夜空\r\n照亮\r\n归途", "夜空\n\n归途"]
            {
                let text = message(input)?;
                let manual = Label { text: &text, ..l };
                let lines = manual.fit(&mut f)?.lines;
                assert_eq!(lines.len(), 3);
                let mut page = vec![];
                manual.draw(&mut f, &mut page, &d)?;
                assert_eq!(page.len(), if lines[1].is_empty() { 2 } else { 3 });
            }
            l.track = 2.;
            l.text = "悉尼 · Sydney";
            l.area = None;
            assert_eq!(l.fit(&mut f)?.gap, 2.);
        }
        Ok(())
    }
    #[test]
    fn trim_scale_print_floor() -> Result<()> {
        let (mut job, table, mut scene) = fixture()?;
        job.print.paper_size = "A4".into();
        let d = Design::new(&job, &table)?;
        let mut f = Fonts::new()?;
        scene.payload.message = "星".repeat(158) + "\n\n";
        for name in ["default", "classic_serif", "calligraphy", "modern_sans"] {
            scene.payload.font_style = name.into();
            let err = lettering(&mut f, &mut vec![], &d, &scene.payload).unwrap_err();
            assert!(err.to_string().contains("寄语在此尺寸下小于 8 pt"));
        }
        job.studio.edition = "editorial".into();
        let editorial = Design::new(&job, &table)?;
        scene.payload.message = "星".repeat(160);
        let err = lettering(&mut f, &mut vec![], &editorial, &scene.payload).unwrap_err();
        assert!(err.to_string().contains("寄语在此尺寸下小于 8 pt"));
        scene.reading.title = "星".repeat(120);

        assert!(
            notes(&mut f, &d, &scene.reading)
                .err()
                .unwrap()
                .to_string()
                .contains("解读文字在此尺寸下小于 8 pt")
        );
        job.print.paper_size = "custom".into();
        job.print.width_mm = Some(179.);
        job.print.height_mm = Some(280.);
        assert!(Design::new(&job, &table).is_err());
        Ok(())
    }
}
