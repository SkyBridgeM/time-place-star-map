use super::*;
use std::io::Cursor;
use std::{collections::VecDeque, sync::Arc};

pub struct Image {
    pub encoded: Option<Arc<Vec<u8>>>,
    pub w: u32,
    pub h: u32,
    pub rgb: Vec<u8>,
    pub alpha: Option<Vec<u8>>,
}
fn recolor(data: &mut [u8], w: usize, h: usize, d: &Design) -> Result<()> {
    let bg = rgb(&d.colors[0])?;
    let change = [0, 1, 5].iter().any(|&i| d.colors[i] != d.original[i]);
    let mut shift = [[0_f32; 3]; 512];
    if change {
        let diff = |i: usize| -> Result<[f32; 3]> {
            let (a, b) = (rgb(&d.colors[i])?, rgb(&d.original[i])?);
            Ok(std::array::from_fn(|j| a[j] as f32 - b[j] as f32))
        };
        let (base, delta, hi) = (diff(0)?, diff(1)?, diff(5)?);
        for g in 0..256 {
            let light = ((g as f32 - 19.) / 62.).clamp(0., 1.);
            let p = ((g as f32 - 81.) / 140.).clamp(0., 1.);
            for j in 0..3 {
                shift[g][j] = delta[j] * (0.55 + 0.45 * light) * (1. - p) + hi[j] * p;
                shift[256 + g][j] = base[j] * (1. - light) + hi[j] * light;
            }
        }
    }
    let squared = |v: usize, n: usize| ((v as f32 + 0.5) / n as f32 - 0.5).powi(2);
    let xx: Vec<_> = (0..w).map(|x| squared(x, w)).collect();
    for (y, row) in data.chunks_exact_mut(w * 3).enumerate() {
        let yy = squared(y, h);
        for (px, &x) in row.chunks_exact_mut(3).zip(&xx) {
            let r = x + yy;
            if r > 0.244 {
                px.copy_from_slice(&bg)
            } else if change {
                let offset = shift[px[1] as usize + if r > 0.1927 { 256 } else { 0 }];
                for j in 0..3 {
                    px[j] = (px[j] as f32 + offset[j]).round_ties_even() as u8
                }
            }
        }
    }
    Ok(())
}
impl Image {
    pub fn jpeg(&self) -> Result<Arc<Vec<u8>>> {
        self.encoded.clone().context("JPEG")
    }
    pub fn mask(&self) -> Result<Vec<u8>> {
        let mut bytes = vec![];
        let mut enc = png::Encoder::new(&mut bytes, self.w, self.h);
        enc.set_color(png::ColorType::Grayscale);
        enc.write_header()?
            .write_image_data(self.alpha.as_ref().context("mask")?)?;
        Ok(bytes)
    }
    pub fn rgba(&self, premultiply: bool) -> Vec<u8> {
        let mut bytes = Vec::with_capacity((self.w * self.h * 4) as usize);
        for (i, p) in self.rgb.chunks_exact(3).enumerate() {
            let a = self.alpha.as_ref().map_or(255, |v| v[i]);
            if premultiply && a != 255 {
                for &v in p {
                    bytes.push(((v as u16 * a as u16 + 127) / 255) as u8)
                }
            } else {
                bytes.extend_from_slice(p)
            }
            bytes.push(a)
        }
        bytes
    }
    pub fn png(&self) -> Result<Vec<u8>> {
        let mut bytes = vec![];
        let mut enc = png::Encoder::new(&mut bytes, self.w, self.h);
        enc.set_color(png::ColorType::Rgba);
        enc.write_header()?.write_image_data(&self.rgba(false))?;
        Ok(bytes)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn all_palettes_against_frozen_rgb() -> Result<()> {
        let t: Table = serde_json::from_str(DESIGN)?;
        let mut job: Job = serde_json::from_str(include_str!("../../golden/original-job.json"))?;
        let src = include_bytes!("../../golden/probe.rgb");
        let expected = include_bytes!("../../golden/palettes.rgb");
        for (i, pal) in PALETTES.iter().enumerate() {
            job.studio.palette = pal.to_string();
            let d = Design::new(&job, &t)?;
            let mut actual = src.to_vec();
            recolor(&mut actual, 64, 64, &d)?;
            let diff = actual
                .iter()
                .zip(&expected[i * src.len()..])
                .filter(|(a, b)| a != b)
                .count();
            assert_eq!(diff, 0, "{pal}");
        }
        Ok(())
    }
}

#[derive(Clone, PartialEq)]
struct Key {
    pole: [f32; 3],
    n: usize,
    colors: Colors,
    preview: bool,
}
#[derive(Default)]
pub(super) struct Textures {
    // Only one uncompressed field, keep small JPEG tiers independent from print.
    raw: Option<([f32; 3], usize, Vec<u8>)>,
    entries: [VecDeque<(Key, Arc<Vec<u8>>)>; 3],
    sheets: [Option<Vec<u8>>; 2],
}
fn jpeg(rgb: &[u8], n: usize, q: u8) -> Result<Vec<u8>> {
    let mut data = vec![];
    let mut enc = jpeg_encoder::Encoder::new(&mut data, q);
    enc.set_sampling_factor(if q == 86 {
        jpeg_encoder::SamplingFactor::F_2_2
    } else {
        jpeg_encoder::SamplingFactor::F_1_1
    });
    enc.encode(rgb, n as u16, n as u16, jpeg_encoder::ColorType::Rgb)?;
    Ok(data)
}
impl Textures {
    pub fn galaxy(
        &mut self,
        d: &Design,
        pole: [f64; 3],
        quality: &str,
        png: bool,
    ) -> Result<Image> {
        let (tier, n, q) = match quality {
            "thumb" => (0, 640, 86),
            "preview" => (1, 1200, 92),
            _ => (2, 5050, if d.preview { 97 } else { 98 }),
        };
        let pole = pole.map(|v| v as f32);
        let key = Key {
            pole,
            n,
            colors: d.colors.clone(),
            preview: d.preview,
        };
        let entries = &mut self.entries[tier];
        let mut image = Image {
            w: n as u32,
            h: n as u32,
            alpha: None,
            rgb: vec![],
            encoded: None,
        };
        if !png && let Some(i) = entries.iter().position(|v| v.0 == key) {
            let entry = entries.remove(i).unwrap();
            image.encoded = Some(entry.1.clone());
            entries.push_front(entry);
            return Ok(image);
        }
        if self.raw.as_ref().is_none_or(|r| r.0 != pole || r.1 != n) {
            self.raw = None;
            self.raw = Some((pole, n, crate::texture::render(n, pole, 42)));
        }
        let raw = &self.raw.as_ref().unwrap().2;
        if !d.preview {
            image.rgb = raw.clone();
            recolor(&mut image.rgb, n, n, d)?;
        }
        if !png {
            let bytes = Arc::new(jpeg(if d.preview { raw } else { &image.rgb }, n, q)?);
            image.rgb = vec![];
            entries.push_front((key, bytes.clone()));
            entries.truncate([12, 8, 3][tier]);
            image.encoded = Some(bytes);
        }
        Ok(image)
    }
    pub fn plate(&mut self, sheet: usize, [l, t, r, b]: [usize; 4], color: &str) -> Result<Image> {
        let entry = &mut self.sheets[sheet];
        if entry.is_none() {
            let src: &[u8] = if sheet == 0 {
                include_bytes!("../../../../time_place_star_map/studio/atlas.png")
            } else {
                include_bytes!("../../../../time_place_star_map/studio/seasons.png")
            };
            let mut reader = png::Decoder::new(Cursor::new(src)).read_info()?;
            let mut buf = vec![0; reader.output_buffer_size().context("plate")?];
            let info = reader.next_frame(&mut buf)?;
            ensure!(
                (info.width, info.height, info.color_type) == (1254, 1254, png::ColorType::Rgb),
                "atlas format"
            );
            let lut: [u8; 256] = std::array::from_fn(|i| {
                ((i as f64 / 255. - 0.025).max(0.).powf(0.84) * 0.9 * 255.).round_ties_even() as u8
            });
            *entry = Some(
                buf.chunks_exact(3)
                    .map(|p| {
                        lut[(19595 * p[0] as usize
                            + 38470 * p[1] as usize
                            + 7471 * p[2] as usize
                            + 32768)
                            >> 16]
                    })
                    .collect(),
            );
        }
        // The original crops extend past the sheet. Pad the overhang with black.
        let data = entry.as_ref().unwrap();
        let mut alpha = vec![0; (r - l) * (b - t)];
        for y in t..b.min(1254) {
            let row = (y - t) * (r - l);
            alpha[row..row + r.min(1254) - l]
                .copy_from_slice(&data[y * 1254 + l..y * 1254 + r.min(1254)]);
        }
        Ok(Image {
            w: (r - l) as u32,
            h: (b - t) as u32,
            rgb: rgb(color)?.repeat(alpha.len()),
            alpha: Some(alpha),
            encoded: None,
        })
    }
}

#[test]
fn print_reference() {
    use sha2::{Digest, Sha256};
    for (pole, hash, jpg) in [
        (
            [0.770102944, -0.626666909, 0.11931086],
            "b92078e5ed0a3ccde4802dfb31d8a0e66d043497db4de94ca2443be4486dfbdf",
            "3e6ae3043b2c5aa65e96a6e3f870145e0a5ee9d62ada7093512f8ce5b4a2eec5",
        ),
        (
            [-0.431466425, -0.792374205, -0.431247789],
            "12ea11feb10c9bca59599dba2c3974f90c3cedec7d795050c0f4d761170990ec",
            "ba2edd1e2c79b1b02b1f23cec157a27a38f1a13eefd87280973144427e85aec6",
        ),
    ] {
        let raw = crate::texture::render(5050, pole.map(|x: f64| x as f32), 42);
        assert_eq!(crate::cache::hex(&Sha256::digest(&raw)), hash);
        assert_eq!(
            crate::cache::hex(&Sha256::digest(jpeg(&raw, 5050, 97).unwrap())),
            jpg
        );
    }
}

#[test]
fn separate_quality_caches_and_recency() -> Result<()> {
    let job: Job = serde_json::from_str(include_str!("../../golden/original-job.json"))?;
    let mut d = Design::new(&job, &TABLE)?;
    d.preview = true;
    let mut textures = Textures::default();
    let pole = [1., 0., 0.];
    let thumb = textures.galaxy(&d, pole, "thumb", false)?;
    let preview = textures.galaxy(&d, pole, "preview", false)?;
    assert_eq!((thumb.w, preview.w), (640, 1200));
    assert_ne!(thumb.jpeg()?, preview.jpeg()?);
    for i in 1..=11 {
        let (y, x) = (i as f64 * 0.1).sin_cos();
        textures.galaxy(&d, [x, y, 0.], "thumb", false)?;
    }
    assert!(Arc::ptr_eq(
        &thumb.jpeg()?,
        &textures.galaxy(&d, pole, "thumb", false)?.jpeg()?
    ));
    textures.galaxy(&d, [0., 0., 1.], "thumb", false)?;
    assert_eq!(textures.entries[0].len(), 12);
    assert!(Arc::ptr_eq(
        &thumb.jpeg()?,
        &textures.galaxy(&d, pole, "thumb", false)?.jpeg()?
    ));
    assert!(Arc::ptr_eq(
        &preview.jpeg()?,
        &textures.galaxy(&d, pole, "preview", false)?.jpeg()?
    ));
    Ok(())
}
