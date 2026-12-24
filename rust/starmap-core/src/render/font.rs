use anyhow::{Context, Result, bail, ensure};
use rustybuzz::{
    Face, UnicodeBuffer,
    ttf_parser::{self as ttf, GlyphId, OutlineBuilder},
};
use std::{
    collections::HashMap,
    fs,
    path::{Path, PathBuf},
};
use tiny_skia::{Path as Outline, PathBuilder, Transform};

const LATIN: [&str; 7] = [
    "EBGaramond-Regular.ttf",
    "EBGaramond-Italic.ttf",
    "BodoniModa-Regular.ttf",
    "BodoniModa-Bold.ttf",
    "Inter-Regular.ttf",
    "Inter-Bold.ttf",
    "IBMPlexMono-Regular.ttf",
];
const CJK: [&str; 7] = [
    "FandolSong-Bold.otf",
    "FandolKai-Regular.otf",
    "LXGWNeoZhiSong.ttf",
    "SourceHanSerifSC-Heavy.otf",
    "SourceHanSansSC-Medium.otf",
    "SourceHanSansSC-Regular.otf",
    "LXGWWenKaiLite-Regular.ttf",
];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct Style(pub char, pub &'static str);
impl Style {
    pub fn preset(idx: usize, role: usize, name: &str) -> Result<Self> {
        let defaults = [
            [Self('d', "book"), Self('c', "song"), Self('c', "song")],
            [Self('D', "poster"), Self('B', "medium"), Self('c', "sans")],
            [Self('d', "kai"), Self('b', "light"), Self('c', "light")],
            [Self('b', "medium"), Self('c', "sans"), Self('c', "thin")],
            [Self('d', "book"), Self('b', "song"), Self('b', "song")],
            [Self('d', "book"), Self('i', "song"), Self('b', "song")],
            [Self('d', "book"), Self('b', "song"), Self('b', "song")],
            [Self('H', "medium"), Self('h', "sans"), Self('h', "sans")],
        ];
        Ok(match (name, role) {
            ("default", _) => defaults[idx][role],
            ("classic_serif", 0) => Self(if idx == 1 { 'D' } else { 'd' }, "book"),
            ("classic_serif", _) => Self('b', "song"),
            ("calligraphy", 0) => Self('i', "kai"),
            ("calligraphy", 2) => Self('b', "wenkai"),
            ("calligraphy", _) => Self('b', "song"),
            ("modern_sans", 0) => Self('H', "medium"),
            ("modern_sans", _) => Self('h', "sans"),
            _ => bail!("未知字体气质 {name}"),
        })
    }
}
fn asian(c: char) -> bool {
    "“”‘’—…".contains(c)
        || matches!(c as u32,0x1100..=0x11ff|0x2e80..=0x30ff|0x3130..=0x318f|0x31f0..=0x31ff|0x3400..=0x4dbf|0x4e00..=0x9fff|0xac00..=0xd7af|0xf900..=0xfaff|0xff00..)
}
fn last_resort(s: &str) -> bool {
    s.replace(' ', "").to_lowercase().contains("lastresort")
}

// Keep font coordinates until a glyph is complete. TrueType control points
// P,Q,R become P,(P+2Q)/3,(R+2Q)/3,R in the cubic representation.
#[derive(Default)]
struct Pen {
    path: PathBuilder,
    x: f32,
    y: f32,
}
impl OutlineBuilder for Pen {
    fn move_to(&mut self, x: f32, y: f32) {
        self.path.move_to(x, y);
        (self.x, self.y) = (x, y)
    }
    fn line_to(&mut self, x: f32, y: f32) {
        self.path.line_to(x, y);
        (self.x, self.y) = (x, y)
    }
    fn quad_to(&mut self, u: f32, v: f32, x: f32, y: f32) {
        self.curve_to(
            (self.x + 2. * u) / 3.,
            (self.y + 2. * v) / 3.,
            (x + 2. * u) / 3.,
            (y + 2. * v) / 3.,
            x,
            y,
        )
    }
    fn curve_to(&mut self, a: f32, b: f32, c: f32, d: f32, x: f32, y: f32) {
        self.path.cubic_to(a, b, c, d, x, y);
        (self.x, self.y) = (x, y)
    }
    fn close(&mut self) {
        self.path.close()
    }
}
fn glyph(face: &ttf::Face, id: GlyphId) -> Option<Outline> {
    let mut pen = Pen::default();
    face.outline_glyph(id, &mut pen)?;
    pen.path
        .finish()
        .filter(|p| p.bounds().width() > 0. && p.bounds().height() > 0.)
}
fn supports(face: &ttf::Face, c: char) -> bool {
    let Some(id) = face.glyph_index(c) else {
        return false;
    };
    id.0 != 0
        && !face
            .names()
            .into_iter()
            .filter(|n| matches!(n.name_id, 1 | 4 | 6 | 16))
            .any(|n| n.to_string().is_some_and(|s| last_resort(&s)))
        && (c.is_whitespace() || glyph(face, id).is_some())
}
fn discover(dir: &Path, files: &mut Vec<PathBuf>) {
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    for entry in entries.flatten() {
        let p = entry.path();
        if entry.file_type().is_ok_and(|t| t.is_dir()) {
            discover(&p, files)
        } else if p.extension().is_some_and(|e| {
            matches!(
                e.to_ascii_lowercase().to_str(),
                Some("otf" | "ttf" | "ttc" | "otc")
            )
        }) && !last_resort(&p.to_string_lossy())
        {
            files.push(p)
        }
    }
}
type Id = (usize, u32);
pub struct Fonts {
    pub minimum: HashMap<String, f32>,
    files: Vec<PathBuf>,
    data: HashMap<usize, Vec<u8>>,
    selected: HashMap<(Style, char), Id>,
}
impl Fonts {
    #[cfg(test)]
    pub fn new() -> Result<Self> {
        Self::open(&crate::default_cache())
    }
    pub fn open(cache: &Path) -> Result<Self> {
        let home = std::env::home_dir().unwrap_or_default();
        let mut files: Vec<_> = LATIN.iter().map(PathBuf::from).collect();
        files.extend(CJK.iter().map(|f| cache.join("fonts").join(f)));
        discover(Path::new("/System/Library/Fonts"), &mut files);
        discover(Path::new("/Library/Fonts"), &mut files);
        discover(&home.join("Library/Fonts"), &mut files);
        for e in fs::read_dir("/System/Library/AssetsV2")
            .into_iter()
            .flatten()
            .flatten()
        {
            if e.file_name()
                .to_string_lossy()
                .starts_with("com_apple_MobileAsset_Font")
            {
                discover(&e.path(), &mut files)
            }
        }
        if cfg!(windows) {
            if let Some(root) = std::env::var_os("WINDIR") {
                discover(&PathBuf::from(root).join("Fonts"), &mut files)
            }
        } else if cfg!(target_os = "linux") {
            for dir in [
                PathBuf::from("/usr/share/fonts"),
                home.join(".local/share/fonts"),
            ] {
                discover(&dir, &mut files)
            }
        }
        files[14..].sort();
        Ok(Self {
            files,
            minimum: HashMap::new(),
            data: [
                (
                    0,
                    include_bytes!(
                        "../../../../time_place_star_map/studio/fonts/EBGaramond-Regular.ttf"
                    )
                    .to_vec(),
                ),
                (
                    1,
                    include_bytes!(
                        "../../../../time_place_star_map/studio/fonts/EBGaramond-Italic.ttf"
                    )
                    .to_vec(),
                ),
                (
                    2,
                    include_bytes!(
                        "../../../../time_place_star_map/studio/fonts/BodoniModa-Regular.ttf"
                    )
                    .to_vec(),
                ),
                (
                    3,
                    include_bytes!(
                        "../../../../time_place_star_map/studio/fonts/BodoniModa-Bold.ttf"
                    )
                    .to_vec(),
                ),
                (
                    4,
                    include_bytes!(
                        "../../../../time_place_star_map/studio/fonts/Inter-Regular.ttf"
                    )
                    .to_vec(),
                ),
                (
                    5,
                    include_bytes!("../../../../time_place_star_map/studio/fonts/Inter-Bold.ttf")
                        .to_vec(),
                ),
                (
                    6,
                    include_bytes!(
                        "../../../../time_place_star_map/studio/fonts/IBMPlexMono-Regular.ttf"
                    )
                    .to_vec(),
                ),
            ]
            .into_iter()
            .collect(),
            selected: HashMap::new(),
        })
    }
    pub fn exclude_corrupted(&mut self, names: &[serde_json::Value]) {
        for (index, name) in CJK.iter().enumerate() {
            if names.iter().any(|v| v == *name) {
                self.files[7 + index] = PathBuf::new()
            }
        }
    }
    fn load(&mut self, i: usize) -> Option<&[u8]> {
        if let std::collections::hash_map::Entry::Vacant(v) = self.data.entry(i) {
            v.insert(fs::read(&self.files[i]).ok()?);
        }
        Some(&self.data[&i])
    }
    fn system(&self, name: &str) -> Option<usize> {
        self.files
            .iter()
            .position(|p| p.file_stem().is_some_and(|s| s == name))
    }
    fn find_face(&mut self, candidates: &[Id], c: char) -> Option<Id> {
        candidates.iter().copied().find(|&(i, j)| {
            self.load(i)
                .and_then(|b| ttf::Face::parse(b, j).ok())
                .is_some_and(|f| supports(&f, c))
        })
    }
    fn select(&mut self, s: Style, c: char) -> Result<Id> {
        if let Some(&id) = self.selected.get(&(s, c)) {
            return Ok(id);
        }
        let mut candidates = Vec::new();
        let mut primary = Vec::new();
        if let Some(i) = "bidDhHm".find(s.0) {
            primary.push((i, 0))
        } else if s.0 == 'c' {
            primary.extend([(9, 0), (7, 0)])
        } else {
            primary.extend([(7, 0), (9, 0)])
        }
        let (family, index) = match s.0 {
            'b' => ("Baskerville", 0),
            'i' => ("Baskerville", 2),
            'd' => ("Didot", 0),
            'D' => ("Didot", 2),
            'h' => ("HelveticaNeue", 0),
            'H' => ("HelveticaNeue", 1),
            'c' => ("Songti", 6),
            'B' => ("Songti", 0),
            _ => ("Menlo", 0),
        };
        if let Some(i) = self.system(family) {
            primary.push((i, index))
        }
        if !asian(c) {
            candidates.extend(&primary)
        }
        let order: &[usize] = match s.1 {
            "book" => &[0, 2],
            "song" => &[2, 0],
            "light" => &[2, 5],
            "poster" => &[3, 0, 2],
            "kai" => &[1, 6, 2],
            "wenkai" => &[6, 2],
            "medium" => &[4, 5],
            "sans" => &[5, 4],
            _ => &[5],
        };
        candidates.extend(order.iter().map(|i| (i + 7, 0)));
        if let Some(id) = self.find_face(&candidates, c) {
            self.selected.insert((s, c), id);
            return Ok(id);
        }
        candidates.clear();
        let sans = matches!(s.1, "medium" | "sans" | "thin");
        let families = if sans {
            ["PingFang", "Songti"]
        } else {
            ["Songti", "PingFang"]
        };
        if matches!(s.1, "kai" | "wenkai")
            && let Some(i) = self.system("Kaiti")
        {
            candidates.push((i, 0))
        }
        for name in families {
            if let Some(i) = self.system(name)
                && let Some(data) = self.load(i)
            {
                let weight: i32 = match s.1 {
                    "book" => 700,
                    "poster" => 900,
                    "thin" | "light" => 300,
                    "medium" => 600,
                    _ => 400,
                };
                let mut faces: Vec<_> = (0..ttf::fonts_in_collection(data).unwrap_or(1))
                    .filter_map(|j| {
                        let face = ttf::Face::parse(data, j).ok()?;
                        let sc = face.names().into_iter().any(|n| {
                            n.name_id == 1 && n.to_string().is_some_and(|s| s.ends_with(" SC"))
                        });
                        Some((!sc, (face.weight().to_number() as i32 - weight).abs(), j))
                    })
                    .collect();
                faces.sort();
                candidates.extend(faces.into_iter().map(|(_, _, j)| (i, j)));
            }
        }
        if asian(c) {
            candidates.extend(primary)
        }
        if let Some(id) = self.find_face(&candidates, c) {
            self.selected.insert((s, c), id);
            return Ok(id);
        }
        // Probe each actual face, releasing unmatched files during exhaustive fallback.
        for i in 0..self.files.len() {
            let loaded = self.data.contains_key(&i);
            let Some(data) = self.load(i) else { continue };
            for j in 0..ttf::fonts_in_collection(data).unwrap_or(1) {
                if ttf::Face::parse(data, j).is_ok_and(|f| supports(&f, c)) {
                    self.selected.insert((s, c), (i, j));
                    return Ok((i, j));
                }
            }
            if !loaded {
                self.data.remove(&i);
            }
        }
        bail!("缺少字形 {c} (U+{:04X})，请安装字体或换字", c as u32)
    }
    fn face(&self, (i, j): Id) -> Result<Face<'_>> {
        Face::from_slice(&self.data[&i], j).context("无效字体面")
    }
    pub fn advance(&mut self, c: char, s: Style) -> Result<f32> {
        let id = self.select(s, c)?;
        let f = self.face(id)?;
        Ok(f.glyph_hor_advance(f.glyph_index(c).context("cmap")?)
            .context("advance")? as f32
            / f.units_per_em() as f32)
    }
    // The result is in ems, with positive Y down and the origin on the baseline.
    pub fn outline(&mut self, text: &str, s: Style) -> Result<Outline> {
        let mut runs: Vec<(Id, String)> = vec![];
        for c in text.chars() {
            let id = self.select(s, c)?;
            if let Some((last, run)) = runs.last_mut()
                && *last == id
            {
                run.push(c)
            } else {
                runs.push((id, c.to_string()))
            }
        }
        let mut path = PathBuilder::new();
        let mut x = 0.;
        for (id, run) in runs {
            let face = self.face(id)?;
            x += shape(&face, &run, x, &mut path)?;
        }
        path.finish().context("文字无可见轮廓")
    }
}
fn shape(face: &Face, text: &str, start: f32, out: &mut PathBuilder) -> Result<f32> {
    let k = 1. / face.units_per_em() as f32;
    let mut buf = UnicodeBuffer::new();
    buf.push_str(text);
    buf.guess_segment_properties();
    let shaped = rustybuzz::shape(face, &[], buf);
    let mut x = 0.;
    for (g, p) in shaped.glyph_infos().iter().zip(shaped.glyph_positions()) {
        let ch = text[g.cluster as usize..]
            .chars()
            .next()
            .context("cluster")?;
        ensure!(g.glyph_id != 0, "缺少字形 {ch} (U+{:04X})", ch as u32);
        if !ch.is_whitespace() {
            let raw = glyph(face, GlyphId(g.glyph_id as u16))
                .with_context(|| format!("字形无轮廓 {ch}"))?;
            let t = Transform::from_row(
                k,
                0.,
                0.,
                -k,
                start + x + p.x_offset as f32 * k,
                -(p.y_offset as f32) * k,
            );
            out.push_path(&raw.transform(t).context("字形坐标")?);
        }
        x += p.x_advance as f32 * k;
    }
    Ok(x)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tiny_skia::PathSegment;
    fn verify(data: &[u8], index: u32, ch: char) -> Result<()> {
        let face = Face::from_slice(data, index).context("face index")?;
        ensure!(supports(&face, ch), "face {index} does not support {ch}");
        let raw = glyph(&face, face.glyph_index(ch).unwrap()).unwrap();
        let b = raw.compute_tight_bounds().unwrap();
        let mut path = PathBuilder::new();
        shape(&face, &ch.to_string(), 0., &mut path)?;
        let path = path.finish().unwrap();
        let r = path.compute_tight_bounds().unwrap();
        let k = face.units_per_em() as f32;
        assert!((r.top() * k + b.bottom()).abs() < 0.01 && (r.bottom() * k + b.top()).abs() < 0.01);
        assert!((r.left() * k - b.left()).abs() < 0.01 && (r.right() * k - b.right()).abs() < 0.01);
        assert!(
            path.segments()
                .any(|seg| matches!(seg, PathSegment::CubicTo(..)))
        );
        assert!(
            !path
                .segments()
                .any(|seg| matches!(seg, PathSegment::QuadTo(..)))
        );
        Ok(())
    }
    #[test]
    fn bundled_and_cached_outlines() -> Result<()> {
        let mut fonts = Fonts::new()?;
        for i in 0..14 {
            let name = fonts.files[i].display().to_string();
            let bytes = fonts.load(i).with_context(|| name.clone())?;
            let face = ttf::Face::parse(bytes, 0)?;
            assert_eq!(face.tables().cff.is_some(), name.ends_with("otf"));
            verify(bytes, 0, if i < 7 { 'R' } else { '星' }).with_context(|| name.clone())?;
        }
        Ok(())
    }
    #[test]
    #[cfg(target_os = "macos")]
    fn actual_collection_faces() -> Result<()> {
        let mut fonts = Fonts::new()?;
        for (name, ch, indices) in [
            ("Songti", '星', [0, 6]),
            ("PingFang", '星', [0, 1]),
            ("Baskerville", 'R', [0, 2]),
        ] {
            let i = fonts.system(name).context(name)?;
            let bytes = fonts.load(i).context(name)?;
            let count = ttf::fonts_in_collection(bytes).context("TTC")?;
            let mut names = vec![];
            for j in indices {
                verify(bytes, j, ch).context(name)?;
                let face = ttf::Face::parse(bytes, j)?;
                let post = face
                    .names()
                    .into_iter()
                    .filter(|n| n.name_id == 6)
                    .find_map(|n| n.to_string())
                    .context("PostScript name")?;
                println!("{name} {j}/{count} {post}");
                names.push(post);
            }
            assert_ne!(names[0], names[1]);
            assert!(ttf::Face::parse(bytes, count).is_err());
        }
        fonts.files[7..14].fill(PathBuf::new());
        let id = fonts.select(Style('h', "song"), '星')?;
        assert_eq!(id.0, fonts.system("Songti").unwrap());
        Ok(())
    }
    #[test]
    fn kerning_and_nonempty_coverage() -> Result<()> {
        let mut f = Fonts::new()?;
        let face = Face::from_slice(f.load(4).unwrap(), 0).unwrap();
        let mut path = PathBuilder::new();
        let av = shape(&face, "AV", 0., &mut path)?;
        let sum = shape(&face, "A", 0., &mut path)? + shape(&face, "V", 0., &mut path)?;
        assert!(av < sum);
        assert!(supports(&face, ' '));
        let empty = '\u{200b}';
        assert!(face.glyph_index(empty).is_some() && !supports(&face, empty));
        assert!(last_resort("Last Resort"));
        let err = f.outline("\u{10ffff}", Style('h', "song")).unwrap_err();
        assert!(err.to_string().contains("U+10FFFF"));
        // With only the curated fonts installed, an unsupported Extension H
        // ideograph must be rejected even if the host adds new system fonts.
        f.files.truncate(14);
        let err = f.outline("\u{323af}", Style('h', "song")).unwrap_err();
        assert!(err.to_string().contains("U+323AF"));

        Ok(())
    }
    #[test]
    fn quadratic_degree_elevation() {
        let mut p = Pen::default();
        p.move_to(0., 0.);
        p.quad_to(3., 6., 9., 0.);
        let path = p.path.finish().unwrap();
        let points = path.points();
        assert_eq!(
            (points[1].x, points[1].y, points[2].x, points[2].y),
            (2., 4., 5., 4.)
        );
        assert!((path.compute_tight_bounds().unwrap().bottom() - 3.).abs() < 1e-6);
    }
}
