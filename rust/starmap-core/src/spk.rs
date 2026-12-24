//! NAIF DAF/SPK Type 2. Times are TDB seconds from J2000, states in km and km/s.
use crate::math::*;
use anyhow::{Context, Result, bail, ensure};
use std::{collections::HashSet, fs, path::Path};

#[derive(Clone, Copy, Default)]
pub struct State {
    pub pos: V,
    pub vel: V,
}
struct Segment {
    body: i32,
    center: i32,
    start: f64,
    end: f64,
    base: usize,
    epoch: f64,
    step: f64,
    size: usize,
    count: usize,
}
pub struct Kernel {
    bytes: Vec<u8>,
    segments: Vec<Segment>,
    little: bool,
}
impl Kernel {
    pub fn open(path: &Path) -> Result<Self> {
        Self::parse(fs::read(path).with_context(|| format!("open {}", path.display()))?)
    }
    fn parse(bytes: Vec<u8>) -> Result<Self> {
        ensure!(
            bytes.len() >= 1024 && bytes.starts_with(b"DAF/SPK "),
            "expected DAF/SPK"
        );
        let little = match &bytes[88..96] {
            b"LTL-IEEE" => true,
            b"BIG-IEEE" => false,
            _ => bail!("unknown DAF encoding"),
        };
        let mut k = Self {
            bytes,
            segments: vec![],
            little,
        };
        ensure!(k.int(8) == 2 && k.int(12) == 6, "invalid SPK ND/NI");
        let mut record = usize::try_from(k.int(76))?;
        let mut seen = HashSet::new();
        while record > 0 {
            ensure!(
                record <= k.bytes.len() / 1024 && seen.insert(record),
                "invalid DAF record chain"
            );
            let h = (record - 1) * 1024;
            record = integer(k.float(h))?;
            let n = integer(k.float(h + 16))?;
            ensure!(n <= 25, "too many DAF summaries");
            for i in 0..n {
                let p = h + 24 + 40 * i;
                let (start, end) = (k.float(p), k.float(p + 8));
                let (body, center) = (k.int(p + 16), k.int(p + 20));
                ensure!(
                    k.int(p + 24) == 1 && k.int(p + 28) == 2,
                    "body {body}: expected J2000 Type 2"
                );
                // DAF addresses are inclusive, one-based double words.
                let first = usize::try_from(k.int(p + 32))?;
                let last = usize::try_from(k.int(p + 36))?;
                ensure!(
                    start <= end && first >= 1 && last >= first + 4 && last <= k.bytes.len() / 8,
                    "invalid segment bounds"
                );
                let base = 8 * (first - 1);
                let trailer = 8 * (last - 4);
                let (epoch, step) = (k.float(trailer), k.float(trailer + 8));
                let size = integer(k.float(trailer + 16))?;
                let count = integer(k.float(trailer + 24))?;
                ensure!(
                    size >= 5
                        && (size - 2) % 3 == 0
                        && count > 0
                        && step > 0.
                        && step.is_finite()
                        && epoch.is_finite()
                        && size.checked_mul(count) == Some((trailer - base) / 8),
                    "invalid Type 2 directory"
                );
                k.segments.push(Segment {
                    body,
                    center,
                    start,
                    end,
                    base,
                    epoch,
                    step,
                    size,
                    count,
                });
            }
        }
        ensure!(!k.segments.is_empty(), "no SPK segments");
        Ok(k)
    }
    fn int(&self, p: usize) -> i32 {
        let a = self.bytes[p..p + 4].try_into().unwrap();
        if self.little {
            i32::from_le_bytes(a)
        } else {
            i32::from_be_bytes(a)
        }
    }
    fn float(&self, p: usize) -> f64 {
        let a = self.bytes[p..p + 8].try_into().unwrap();
        if self.little {
            f64::from_le_bytes(a)
        } else {
            f64::from_be_bytes(a)
        }
    }
    pub fn has(&self, id: i32) -> bool {
        self.segments.iter().any(|s| s.body == id)
    }
    pub fn state(&self, mut id: i32, t: f64) -> Result<State> {
        let mut v = State::default();
        for _ in 0..=self.segments.len() {
            if id == 0 {
                return Ok(v);
            }
            let s = self
                .segments
                .iter()
                .rev()
                .find(|s| s.body == id && t >= s.start && t <= s.end)
                .with_context(|| format!("no SPK coverage for body {id} at ET {t}"))?;
            let j = (((t - s.epoch) / s.step).floor() as usize).min(s.count - 1);
            let p = s.base + j * s.size * 8;
            let radius = self.float(p + 8);
            let x = (t - self.float(p)) / radius;
            ensure!(
                radius > 0. && x.abs() <= 1.00000001,
                "invalid Chebyshev interval"
            );
            let n = (s.size - 2) / 3;
            for axis in 0..3 {
                let start = p + 16 + 8 * axis * n;
                let (pos, deriv) = cheby(x, (0..n).map(|j| self.float(start + 8 * j)));
                v.pos[axis] += pos;
                v.vel[axis] += deriv / radius;
            }
            id = s.center;
        }
        bail!("cyclic SPK center chain")
    }
}

fn integer(x: f64) -> Result<usize> {
    ensure!(
        x >= 0. && x <= u32::MAX as f64 && x.fract() == 0.,
        "invalid SPK integer"
    );
    Ok(x as usize)
}

// T(n+1)=2xT(n)-T(n-1), differentiated in the same pass.
fn cheby(x: f64, coeff: impl Iterator<Item = f64>) -> (f64, f64) {
    let (mut pos, mut vel) = (0., 0.);
    let (mut prev, mut cur, mut dp, mut dc) = (1., x, 0., 1.);
    for (i, c) in coeff.enumerate() {
        if i == 0 {
            pos = c;
            continue;
        }
        pos += c * cur;
        vel += c * dc;
        (dp, dc) = (dc, 2. * cur + 2. * x * dc - dp);
        (prev, cur) = (cur, 2. * x * cur - prev);
    }
    (pos, vel)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn derivative_and_bounds() {
        assert_eq!(cheby(0.5, [1., 2., 3.].into_iter()), (0.5, 8.));
        assert!(Kernel::parse(vec![0; 1024]).is_err());
        let k = Kernel::open(&crate::default_cache().join("skyfield/de440s.bsp")).unwrap();
        for id in [399, 301, 199, 299, 4, 5, 6, 10] {
            let v = k.state(id, 0.).unwrap();
            let fd = scale(
                sub(
                    k.state(id, 10.).unwrap().pos,
                    k.state(id, -10.).unwrap().pos,
                ),
                0.05,
            );
            assert!(norm(sub(fd, v.vel)) < 1e-6);
        }
        assert!(k.state(399, 1e11).is_err());
    }
}
