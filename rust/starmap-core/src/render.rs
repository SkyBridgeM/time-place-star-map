mod font;
mod layout;
mod output;
mod pdf;
mod pixels;
use crate::{
    DataCache, Engine, Sky,
    civil::{self, Civil},
};
use anyhow::{Context, Result, bail, ensure};
use chrono::{Datelike, Timelike};
use font::Fonts;
use pixels::Image;
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
    sync::LazyLock,
};
mod art;
mod notes;
pub const DESIGN: &str = include_str!("../data/design.json");
pub const EDITIONS: [&str; 8] = [
    "museum",
    "editorial",
    "celestial",
    "archive",
    "folio",
    "oriental",
    "horizon",
    "meridian",
];
static TABLE: LazyLock<Table> = LazyLock::new(|| serde_json::from_str(DESIGN).unwrap());

use tiny_skia::PathBuilder;

const PT: f32 = 72. / 25.4;
pub const PALETTES: [&str; 12] = [
    "original", "pine", "blue", "clay", "wine", "mono", "amber", "plum", "frost", "moss", "sunset",
    "gold",
];
type Colors = [String; 6];
type Spec = (String, f32);
#[derive(Deserialize)]
struct Table {
    #[serde(rename = "paletteMode")]
    modes: Vec<String>,
    originals: Vec<Colors>,
    roles: Vec<HashMap<String, usize>>,
    dark: Vec<Colors>,
    palettes: Vec<Colors>,
    sizes: HashMap<String, Option<[f32; 2]>>,
}
#[derive(Deserialize)]
struct Print {
    paper_size: String,
    width_mm: Option<f32>,
    height_mm: Option<f32>,
    #[serde(default)]
    bleed_mm: f32,
    #[serde(default)]
    reading_page: bool,
}
#[derive(Deserialize)]
struct Studio {
    edition: String,
    palette: String,
    inks: Option<serde_json::Value>,
}
#[derive(Deserialize)]
struct Job {
    studio: Studio,
    print: Print,
}
struct Design {
    preview: bool,
    idx: usize,
    w: f32,
    h: f32,
    b: f32,
    scale: f32,
    x: f32,
    y: f32,
    colors: Colors,
    original: Colors,
    roles: HashMap<String, usize>,
}
impl Design {
    fn new(job: &Job, table: &Table) -> Result<Self> {
        let p = &job.print;
        let [w, h] = match p.paper_size.as_str() {
            "custom" => {
                let (w, h) = (
                    p.width_mm.context("width_mm")?,
                    p.height_mm.context("height_mm")?,
                );
                ensure!(
                    (180.0..=800.).contains(&w)
                        && h > 0.
                        && h <= 1200.
                        && (0.6..=0.8).contains(&(w / h)),
                    "自定义尺寸越界"
                );
                [w, h]
            }
            "A1" | "A2" | "A3" | "A4" => table
                .sizes
                .get(&p.paper_size)
                .copied()
                .flatten()
                .context("纸张尺寸")?,
            _ => bail!("未知纸张"),
        };
        let b = p.bleed_mm;
        ensure!(b == 0. || b == 3., "出血须为 0 或 3 mm");
        let st = &job.studio;
        let idx = EDITIONS
            .iter()
            .position(|x| *x == st.edition)
            .context("版式")?;
        let pal = PALETTES
            .iter()
            .position(|x| *x == st.palette)
            .context("配色")?;
        let original = table.originals[idx].clone();
        let colors = if let Some(value) = &st.inks {
            let v = if value.as_array().is_some_and(|a| matches!(a.len(), 4 | 8)) {
                value.get(idx).context("版式缺少色槽")?
            } else {
                value
            };
            let mut c: Colors = serde_json::from_value(v.clone())?;
            for s in &mut c {
                rgb(s)?;
                *s = s.trim_start_matches('#').to_ascii_lowercase()
            }
            c
        } else if pal == 0 {
            original.clone()
        } else if table.modes[idx] == "dark" {
            table.dark[pal - 1].clone()
        } else {
            table.palettes[pal - 1].clone()
        };
        let scale = (w / 420.).min(h / 594.);
        Ok(Self {
            preview: false,
            idx,
            w,
            h,
            b,
            x: (w - 420. * scale) / 2.,
            y: (h - 594. * scale) / 2.,
            scale,
            colors,
            original,
            roles: table.roles[idx].clone(),
        })
    }
    fn paper(&self) -> (f32, f32) {
        (self.w + 2. * self.b, self.h + 2. * self.b)
    }
    fn dy(&self, low: f32, adjust: bool) -> f32 {
        if self.idx > 3 || self.y <= 0. || !adjust {
            return 0.;
        }
        let shift = 0.55 * self.y / self.scale;
        if low < [44., 136., 41., 54.][self.idx] {
            -shift
        } else if low > [438., 537., 449., 455.][self.idx] {
            shift
        } else {
            0.
        }
    }
    fn check_trim(&self, p: &tiny_skia::Path) -> Result<()> {
        let r = p.compute_tight_bounds().context("文字边界")?;
        ensure!(
            r.left() * self.scale + self.x >= 0.
                && r.right() * self.scale + self.x <= self.w
                && r.top() * self.scale + self.y >= 0.
                && r.bottom() * self.scale + self.y <= self.h,
            "文字越过裁切线 {r:?}"
        );
        Ok(())
    }
    fn brush(&self, (code, a): Spec, low: f32, edge: bool) -> Result<Ink> {
        ensure!((0.0..=1.).contains(&a), "透明度越界");
        if let Some(slot) = code.strip_prefix('@') {
            return Ok(Ink(rgb(&self.colors[slot.parse::<usize>()?])?, a));
        }
        let mut role = self.roles.get(&code).copied();
        if role == Some(1)
            && ((self.idx == 1 && !edge)
                || (self.idx == 0 && low > 430. && self.colors[3] != self.original[3]))
        {
            role = Some(3)
        }
        let value = role
            .filter(|&i| self.colors[i] != self.original[i])
            .map_or(&code, |i| &self.colors[i]);
        Ok(Ink(rgb(value)?, a))
    }
}
fn rgb(code: &str) -> Result<[u8; 3]> {
    let s = code.strip_prefix('#').unwrap_or(code);
    ensure!(
        s.len() == 6 && s.bytes().all(|v| v.is_ascii_hexdigit()),
        "无效颜色 {code}"
    );
    let [_, r, g, b] = u32::from_str_radix(s, 16)?.to_be_bytes();
    Ok([r, g, b])
}
#[derive(Clone, Copy)]
struct Ink([u8; 3], f32);
impl Ink {
    fn solid(s: &str) -> Result<Self> {
        Ok(Self(rgb(s)?, 1.))
    }
}
enum Item {
    Dot(f32, f32, f32, Ink),
    Path(tiny_skia::Path, Option<Ink>, Option<Ink>, f32, u8),
    Image([f32; 4], Image),
}
type Page = Vec<Item>;

// The legend format has one absolute M/L/C/Z command per segment.
fn parse_path(s: &str) -> Result<tiny_skia::Path> {
    let mut p = PathBuilder::new();
    let mut ops = s.match_indices(['M', 'L', 'C', 'Z']).peekable();
    ensure!(s.starts_with('M'), "路径须以 M 开始");
    while let Some((at, op)) = ops.next() {
        let end = ops.peek().map_or(s.len(), |v| v.0);
        let mut args = s[at + 1..end].split_whitespace();
        let mut next = || -> Result<f32> { Ok(args.next().context("路径坐标")?.parse()?) };
        match op {
            "M" => p.move_to(next()?, next()?),
            "L" => p.line_to(next()?, next()?),
            "C" => p.cubic_to(next()?, next()?, next()?, next()?, next()?, next()?),
            _ => p.close(),
        }
        ensure!(args.next().is_none(), "多余路径坐标");
    }
    p.finish().context("空路径")
}

// Preserve unknown Studio fields (including frame and example_fields) on round trip.
#[derive(Clone, Debug, serde::Serialize)]
#[serde(transparent)]
pub struct Project(Value);
impl Project {
    pub fn parse(bytes: &[u8]) -> Result<Self> {
        let v: Value = serde_json::from_slice(bytes)?;
        ensure!(
            v.is_object() && v.get("format").is_none_or(|s| s == "time-place-star-map"),
            "Invalid Star Map project"
        );
        let cfg = v.get("config").unwrap_or(&v);
        ensure!(
            cfg["event"].is_object() && cfg["studio"].is_object(),
            "expected event and studio"
        );
        let _ = settings(cfg)?;
        let st = &cfg["studio"];
        ensure!(
            matches!(
                text(st, "language", "classic"),
                "classic" | "zh" | "en" | "both"
            ),
            "未知印刷语言"
        );
        font::Style::preset(0, 0, text(st, "font_style", "default"))?;
        Ok(Self(v))
    }
    pub fn config_mut(&mut self) -> &mut Value {
        if self.0.get("config").is_some() {
            &mut self.0["config"]
        } else {
            &mut self.0
        }
    }
    pub fn config(&self) -> &Value {
        self.0.get("config").unwrap_or(&self.0)
    }
}

fn settings(cfg: &Value) -> Result<(Job, Design)> {
    let mut v = cfg.clone();
    let st = v["studio"].as_object_mut().context("studio")?;
    st.entry("palette").or_insert(json!("original"));
    let pr = v
        .as_object_mut()
        .context("project")?
        .entry("print")
        .or_insert(json!({}));
    pr.as_object_mut()
        .context("print")?
        .entry("paper_size")
        .or_insert(json!("A2"));
    let job: Job = serde_json::from_value(v)?;
    let design = Design::new(&job, &TABLE)?;
    Ok((job, design))
}

fn offset(s: i32) -> String {
    let n = s.abs();
    let mut text = format!(
        "{}{:02}:{:02}",
        if s < 0 { "-" } else { "+" },
        n / 3600,
        n / 60 % 60
    );
    if n % 60 != 0 {
        text.push_str(&format!(":{:02}", n % 60))
    }
    text
}
fn text<'a>(v: &'a Value, key: &str, fallback: &'a str) -> &'a str {
    v[key]
        .as_str()
        .filter(|s| !s.is_empty())
        .unwrap_or(fallback)
}
struct Request {
    payload: layout::Payload,
    options: HashMap<String, bool>,
    civil: Civil,
    lat: f64,
    lon: f64,
    approx: bool,
    ambiguous: bool,
    quality: String,
    subtitle: String,
}
impl Request {
    fn new(v: &Value) -> Result<Self> {
        let cfg = v.get("config").unwrap_or(v);
        let st = cfg.get("studio").unwrap_or(cfg);
        let dm = &cfg["display_metadata"];
        let ev = &cfg["event"];
        let coord = |k: &str| {
            ev[k]
                .as_f64()
                .or_else(|| ev[k].as_str()?.parse().ok())
                .with_context(|| format!("invalid {k}"))
        };
        let (lat, lon) = (coord("latitude")?, coord("longitude")?);
        ensure!(
            (-90.0..=90.).contains(&lat) && (-180.0..=180.).contains(&lon),
            "coordinates out of range"
        );
        let zone = civil::resolve_timezone(lat, lon, ev["timezone"].as_str())?;
        let off = ev["utc_offset"].as_str().filter(|s| !s.is_empty());
        let fold = match &ev["fold"] {
            Value::Null => None,
            Value::String(s) if s.is_empty() => None,
            Value::String(s) => Some(s.parse::<u8>()?),
            v => Some(serde_json::from_value(v.clone())?),
        };
        let civil = civil::parse_local_datetime(
            text(ev, "date", "").trim(),
            text(ev, "time", "").trim(),
            &zone,
            fold.or_else(|| off.is_none().then_some(0)),
            off,
        )?;
        let ambiguous = civil.offsets.len() > 1 && off.is_none() && fold.is_none();
        let place = text(ev, "place", "").trim();
        ensure!(!place.is_empty(), "请输入地点");
        let place = text(ev, "display_place", place).trim().to_owned();
        let language = text(st, "language", "classic");
        ensure!(
            matches!(language, "classic" | "zh" | "en" | "both"),
            "未知印刷语言"
        );
        let font_style = text(st, "font_style", "default");
        font::Style::preset(0, 0, font_style)?;
        let heading = text(cfg, "heading", text(dm, "title", ""))
            .trim()
            .to_owned();
        let message = layout::message(text(cfg, "message", text(dm, "custom_message", "")))?;
        let subtitle = text(cfg, "subtitle", text(dm, "subtitle", ""))
            .trim()
            .to_owned();
        ensure!(
            place.chars().count() <= 120
                && heading.chars().count() <= 80
                && subtitle.chars().count() <= 80,
            "地名最多 120 字，标题、副标题最多 80 字"
        );
        let options: HashMap<String, bool> =
            serde_json::from_value(st.get("options").cloned().unwrap_or(json!({})))?;
        ensure!(
            options.keys().all(|k| matches!(
                k.as_str(),
                "lines" | "labels" | "engravings" | "moon" | "sun" | "expanded"
            )),
            "显示选项无效"
        );
        let quality = text(cfg, "quality", "print");
        ensure!(
            matches!(quality, "print" | "preview" | "thumb"),
            "未知渲染质量"
        );
        let approx = match text(ev, "time_precision", "exact") {
            "approximate" => true,
            "exact" => false,
            _ => bail!("time_precision"),
        };
        Ok(Self {
            payload: layout::Payload {
                event: layout::Event { place },
                heading,
                message,
                language: language.into(),
                font_style: font_style.into(),
            },
            civil,
            lat,
            lon,
            approx,
            ambiguous,
            options,
            quality: quality.into(),
            subtitle,
        })
    }
    fn enabled(&self, k: &str) -> bool {
        self.options.get(k).copied().unwrap_or(match k {
            "sun" => false,
            "expanded" => self.lang() != "classic",
            _ => true,
        })
    }
    fn lang(&self) -> &str {
        &self.payload.language
    }
    fn offsets(&self) -> Value {
        if let [a, b] = self.civil.offsets[..] {
            json!({"0":offset(a),"1":offset(b)})
        } else {
            json!({})
        }
    }
    fn time(&self) -> String {
        let t = self.civil.local;
        format!(
            "{}{}",
            if self.approx { "~" } else { "" },
            t.format(if t.second() == 0 { "%H:%M" } else { "%H:%M:%S" })
        )
    }
    fn utc(&self) -> chrono::DateTime<chrono::Utc> {
        chrono::DateTime::from_timestamp(self.civil.utc, 0).unwrap()
    }
    fn long(&self) -> bool {
        !(1849..=2150).contains(&self.utc().year())
    }
    fn bodies(&self, sky: &Sky) -> Vec<&'static str> {
        [
            "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
        ]
        .into_iter()
        .filter(|&s| {
            sky.visible.contains_key(s)
                && match s {
                    "Moon" => self.enabled("moon"),
                    "Sun" => self.enabled("sun"),
                    _ => true,
                }
        })
        .collect()
    }
}

struct Loaded {
    revision: Vec<Option<crate::cache::Revision>>,
    long: bool,
    engine: Engine,
    fonts: Fonts,
    last: Option<((i64, f64, f64, String), Sky)>,
}
pub struct StudioEngine {
    root: PathBuf,
    cache: DataCache,
    loaded: Option<Loaded>,
    textures: pixels::Textures,
}
impl Default for StudioEngine {
    fn default() -> Self {
        Self::new(&crate::default_cache())
    }
}
impl StudioEngine {
    pub fn new(root: &Path) -> Self {
        Self {
            root: root.to_owned(),
            cache: DataCache::default(),
            loaded: None,
            textures: pixels::Textures::default(),
        }
    }
    pub fn data_status(&mut self) -> Value {
        self.cache.status(&self.root)
    }
    fn prepare(&mut self, r: &Request) -> Result<&mut Loaded> {
        let long = r.long();
        let revision = self.cache.revisions(&self.root, long);
        if self
            .loaded
            .as_ref()
            .is_none_or(|l| l.revision != revision || l.long != long)
        {
            let status = self.data_status();
            for dataset in status["datasets"].as_array().unwrap() {
                if long && dataset["id"] == "de440s" {
                    continue;
                }
                ensure!(
                    dataset["offline_ready"] == true,
                    "{}: {}",
                    dataset["filename"],
                    dataset["state"]
                );
            }
            let ephemeris = self.root.join("skyfield/de440.bsp");
            let engine = Engine::open(&self.root, long.then_some(ephemeris.as_path()))?;
            let mut fonts = Fonts::open(&self.root)?;
            fonts.exclude_corrupted(status["fonts"]["corrupted"].as_array().unwrap());
            self.loaded = Some(Loaded {
                revision,
                long,
                engine,
                fonts,
                last: None,
            });
        }
        let l = self.loaded.as_mut().unwrap();
        l.fonts.minimum.clear();
        let key = (r.civil.utc, r.lat, r.lon, r.civil.zone.clone());
        if l.last.as_ref().is_none_or(|v| v.0 != key) {
            l.last = Some((key, l.engine.compute(&r.civil, r.lat, r.lon)?))
        }
        Ok(l)
    }
    fn build(&mut self, r: &Request, d: &Design, png: bool) -> Result<art::Artwork> {
        self.prepare(r)?;
        let l = self.loaded.as_mut().unwrap();
        art::build(
            d,
            r,
            &l.last.as_ref().unwrap().1,
            &mut l.fonts,
            &mut self.textures,
            png,
        )
    }
    pub fn render(&mut self, input: &Value) -> Result<Value> {
        use base64::{Engine as _, engine::general_purpose::STANDARD};
        self.render_with_images(input, |mime, data| {
            json!(format!("data:{mime};base64,{}", STANDARD.encode(data)))
        })
    }

    /// Keep image bytes out of JSON for hosts with binary transports.
    pub fn render_with_images(
        &mut self,
        input: &Value,
        mut image: impl FnMut(&str, &[u8]) -> Value,
    ) -> Result<Value> {
        let cfg = input.get("config").unwrap_or(input);
        let r = Request::new(input)?;
        let studio = cfg.get("studio").unwrap_or(cfg);
        let mut design = json!({"studio":studio});
        if let Some(print) = cfg.get("print") {
            design["print"] = print.clone();
        }
        let (_, mut d) = settings(&design)?;
        d.preview = true;
        if r.ambiguous {
            return Ok(json!({"offsets":r.offsets()}));
        }
        let art = self.build(&r, &d, false)?;
        let l = self.loaded.as_ref().unwrap();
        let sky = &l.last.as_ref().unwrap().1;
        let positions: std::collections::BTreeMap<_, _> = sky
            .positions
            .iter()
            .map(|(k, p)| (k, [p.alt, p.az]))
            .collect();
        let reading = notes::notes(&r, sky, d.idx, &art.plates);
        let items = art
            .page
            .into_iter()
            .map(|item| scene_item(item, &mut image))
            .collect::<Result<Vec<_>>>()?;
        Ok(
            json!({"items":items,"reading":reading,"word_count":art.words,"plates":art.plates,
            "min_scale":l.fonts.minimum,"stars":sky.chart.stars.len(),"daylight":sky.light=="白昼",
            "bodies":r.bodies(sky),"utc":r.utc().to_rfc3339(),"timezone":r.civil.zone,"offset":offset(r.civil.offset_seconds),"offsets":r.offsets(),"fold":r.civil.fold,
            "sky":{"phase":sky.phase,"moon":sky.moon,"angle":sky.angle,"light":sky.light,"polar":sky.polar,"fraction":sky.fraction,"positions":positions}}),
        )
    }
    pub fn export(&mut self, project: &Project, fmt: &str) -> Result<Vec<u8>> {
        ensure!(matches!(fmt, "svg" | "png" | "pdf"), "支持 svg、png、pdf");
        let (job, d) = settings(project.config())?;
        let mut r = Request::new(project.config())?;
        ensure!(
            !r.ambiguous,
            "choose event.fold or utc_offset: {}",
            r.offsets()
        );
        r.quality = "print".into();
        let art = self.build(&r, &d, fmt == "png")?;
        match fmt {
            "svg" => output::svg(&d, art.page),
            "png" => output::png(&d, art.page),
            _ => {
                let notes = if job.print.reading_page {
                    let l = self.loaded.as_mut().unwrap();
                    let n = notes::notes(&r, &l.last.as_ref().unwrap().1, d.idx, &art.plates);
                    Some(layout::notes(
                        &mut l.fonts,
                        &d,
                        &serde_json::from_value(n)?,
                    )?)
                } else {
                    None
                };
                pdf::write(&d, art.page, notes)
            }
        }
    }
}
fn scene_item(item: Item, image: &mut impl FnMut(&str, &[u8]) -> Value) -> Result<Value> {
    let paint = |Ink([r, g, b], a)| json!([format!("#{r:02x}{g:02x}{b:02x}"), a]);
    Ok(match item {
        Item::Dot(x, y, r, c) => json!(["dot", x, y, r, paint(c)]),
        Item::Path(p, f, e, w, z) => json!([
            "path",
            output::path_data(&p)?,
            f.map(paint),
            e.map(paint),
            w,
            z
        ]),
        Item::Image([x, y, w, h], im) => {
            let uri = if im.alpha.is_some() {
                image("image/png", &im.mask()?)
            } else {
                image("image/jpeg", &im.jpeg()?)
            };
            json!(["img", x, y, w, h, uri])
        }
    })
}
