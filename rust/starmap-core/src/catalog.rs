use crate::{
    frames::{AS, Frame},
    math::*,
    observe::{AU, Observer, Point},
};
use anyhow::{Context, Result, ensure};
use serde_json::Value;
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    fs,
    io::{BufRead, BufReader},
    path::Path,
};

struct Star {
    hip: u32,
    mag: f64,
    ra: f64,
    dec: f64,
    parallax: f64,
    pm_ra: f64,
    pm_dec: f64,
}
fn parse(line: &str) -> Result<Option<Star>> {
    let v: Vec<_> = line.splitn(15, '|').map(str::trim).collect();
    ensure!(v.len() >= 14, "short Hipparcos row");
    if [5, 8, 9].iter().any(|&i| v[i].is_empty()) {
        return Ok(None);
    }
    let number = |i: usize| {
        if v[i].is_empty() {
            Ok(f64::NAN)
        } else {
            v[i].parse::<f64>()
        }
    };
    Ok(Some(Star {
        hip: v[1].parse()?,
        mag: number(5)?,
        ra: number(8)?.to_radians(),
        dec: number(9)?.to_radians(),
        parallax: number(11)?,
        pm_ra: number(12)?,
        pm_dec: number(13)?,
    }))
}
impl Star {
    fn apparent(&self, obs: &Observer, f: &Frame) -> Point {
        let d = direction(self.ra, self.dec);
        let (s, c) = self.ra.sin_cos();
        let (u, v) = self.dec.sin_cos();
        let tangent = add(
            scale([-s, c, 0.], self.pm_ra),
            scale([-u * c, -u * s, v], self.pm_dec),
        );
        let mas = AS * 0.001;
        let parallax = if self.parallax > 0. {
            self.parallax
        } else {
            1e-6
        };
        let distance = AU / (parallax * mas).sin();
        // Hipparcos epoch J1991.25; include differential barycentric light time.
        let years = 8.75 + (f.et + dot(d, obs.state.pos) / 299792.458) / (86400. * 365.25);
        let p = add(scale(d, distance), scale(tangent, years * AU / parallax));
        Point::new(f.local, obs.apparent(sub(p, obs.state.pos)))
    }
}

struct Constellation {
    code: String,
    lines: Vec<Vec<u32>>,
}
pub(crate) struct Catalog {
    stars: Vec<Star>,
    index: HashMap<u32, usize>,
    cons: Vec<Constellation>,
}
pub struct VisibleStar {
    pub hip: u32,
    pub mag: f64,
    pub point: Point,
}
#[derive(Default)]
pub struct Chart {
    pub stars: Vec<VisibleStar>,
    pub segments: Vec<[[f64; 2]; 2]>,
    pub centres: BTreeMap<String, [f64; 2]>,
    pub pole: V,
    pub ecliptic: Vec<Point>,
    pub equator: Vec<[f64; 2]>,
}
impl Catalog {
    pub fn read(cache: &Path) -> Result<Self> {
        let source = BufReader::new(fs::File::open(cache.join("skyfield/hip_main.dat"))?);
        let mut stars = Vec::new();
        for line in source.lines() {
            if let Some(s) = parse(&line?)? {
                stars.push(s);
            }
        }
        ensure!(!stars.is_empty(), "empty Hipparcos catalog");
        let index = stars.iter().enumerate().map(|(i, s)| (s.hip, i)).collect();
        let file = cache.join("stellarium/western-014fbb5e59233d133c22f9811af96b67d05a95c9.json");
        let root: Value = serde_json::from_slice(&fs::read(file)?)?;
        let mut cons = vec![];
        for obj in root["constellations"]
            .as_array()
            .context("no constellations")?
        {
            let code = obj["id"]
                .as_str()
                .context("missing id")?
                .split_whitespace()
                .last()
                .context("empty id")?
                .to_owned();
            let mut lines = vec![];
            if let Some(list) = obj["lines"].as_array() {
                for line in list {
                    lines.push(
                        line.as_array()
                            .context("invalid polyline")?
                            .iter()
                            .filter_map(|v| {
                                v.as_u64()
                                    .and_then(|id| id.try_into().ok())
                                    .or_else(|| v.as_str()?.parse().ok())
                            })
                            .collect(),
                    );
                }
            }
            cons.push(Constellation { code, lines });
        }
        Ok(Self { stars, index, cons })
    }
    pub fn len(&self) -> usize {
        self.stars.len()
    }
    pub fn project(&self, obs: &Observer, f: &Frame) -> Chart {
        let mut chart = Chart::default();
        let all: Vec<_> = self.stars.iter().map(|s| s.apparent(obs, f)).collect();
        let mut selected = HashSet::new();
        for (s, &point) in self.stars.iter().zip(&all) {
            if point.alt >= 0. && s.mag <= 6.5 {
                selected.insert(s.hip);
                chart.stars.push(VisibleStar {
                    hip: s.hip,
                    mag: s.mag,
                    point,
                });
            }
        }
        chart.stars.sort_by(|a, b| b.mag.total_cmp(&a.mag));
        for c in &self.cons {
            let mut unique = HashSet::new();
            let mut points = vec![];
            for line in &c.lines {
                for id in line {
                    if selected.contains(id) {
                        unique.insert(id);
                        points.push(all[self.index[id]].xy);
                    }
                }
                for edge in line.windows(2) {
                    if let (Some(&i), Some(&j)) =
                        (self.index.get(&edge[0]), self.index.get(&edge[1]))
                        && all[i].alt >= 0.
                        && all[j].alt >= 0.
                    {
                        chart.segments.push([all[i].xy, all[j].xy]);
                    }
                }
            }
            if unique.len() >= 3 {
                // Preserve repeated vertices in the centroid, as in projected_sky.
                chart.centres.insert(
                    c.code.clone(),
                    std::array::from_fn(|i| {
                        points.iter().map(|p| p[i]).sum::<f64>() / points.len() as f64
                    }),
                );
            }
        }
        // Same least-squares rotation as v1.9. Project only the Galactic pole:
        // solve (Aᵀ A) w = pole once and apply Bᵀ A w to the local directions.
        let pole = direction(192.85948_f64.to_radians(), 27.12825_f64.to_radians());
        let mut gram = [[0.; 3]; 3];
        let mut cross = [[0.; 3]; 3];
        for (s, p) in self.stars.iter().zip(&all) {
            let a = direction(s.ra, s.dec);
            let [n, e, u] = direction(p.az.to_radians(), p.alt.to_radians());
            for i in 0..3 {
                gram[i] = add(gram[i], scale(a, a[i]));
                cross[i] = add(cross[i], scale([-e, -n, u], a[i]));
            }
        }
        // Positive definite for the all-sky catalogue.
        let mut rhs = pole;
        for i in 0..3 {
            let inv = 1. / gram[i][i];
            gram[i] = scale(gram[i], inv);
            rhs[i] *= inv;
            for j in 0..3 {
                if i != j {
                    rhs[j] -= gram[j][i] * rhs[i];
                    gram[j] = sub(gram[j], scale(gram[i], gram[j][i]));
                }
            }
        }
        chart.pole = mv(transpose(cross), rhs).map(|x| (x * 1e9).round_ties_even() / 1e9);
        let inv = transpose(f.ecliptic);
        chart.ecliptic = (0..5000)
            .map(|i| {
                let lam = std::f64::consts::TAU * i as f64 / 4999.;
                let p = scale(mv(inv, direction(lam, 0.)), AU / (AS * 1e-9));
                Point::new(f.local, obs.apparent(sub(p, obs.state.pos)))
            })
            .collect();
        // True equator of date. Hour angle ±90° is exactly on the horizon.
        // Local basis is north/east/up. At the poles the whole circle is visible.
        let (s, c) = f.latitude.sin_cos();
        let full = c.abs() < 1e-14;
        chart.equator = (0..=if full { 5000 } else { 2500 })
            .map(|i| {
                let (u, v) = (std::f64::consts::PI * (i as f64 / 2500. - 0.5)).sin_cos();
                let alt = (c * v).max(0.).atan2((s * v).hypot(u));
                let az = (-u).atan2(-s * v);
                let [x, y] = crate::sky_project(alt.to_degrees(), az.to_degrees());
                [x, -y]
            })
            .collect();
        chart
    }
}

#[test]
fn missing_astrometry() {
    let s = parse("H|1| | | | 6.1| | |12|10| | | | | ")
        .unwrap()
        .unwrap();
    assert!(s.parallax.is_nan() && s.pm_ra.is_nan() && s.pm_dec.is_nan());
    assert!(
        parse("H|1| | | | 6.1| | | |10| | | | | ")
            .unwrap()
            .is_none()
    );
}
