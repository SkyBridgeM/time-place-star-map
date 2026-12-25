//! Offline, airless WGS84 sky geometry. Angles in degrees, latitude first.
mod catalog;
pub mod civil;
mod frames;
mod math;
mod observe;
pub mod reading;
mod spk;

use anyhow::{Result, ensure};
pub use catalog::{Chart, VisibleStar};
use civil::Civil;
use frames::Frame;
use math::*;
use observe::Observer;
pub use observe::{Point, sky_project};
use std::{
    collections::BTreeMap,
    path::{Path, PathBuf},
};

pub fn default_cache() -> PathBuf {
    if let Some(path) = std::env::var_os("TPSM_CACHE_DIR") {
        return path.into();
    }
    let home = std::env::home_dir().unwrap_or_default();
    let base = if cfg!(windows) {
        std::env::var_os("LOCALAPPDATA").map_or_else(|| home.join("AppData/Local"), PathBuf::from)
    } else if cfg!(target_os = "macos") {
        home.join("Library/Caches")
    } else {
        std::env::var_os("XDG_CACHE_HOME").map_or_else(|| home.join(".cache"), PathBuf::from)
    };
    base.join("time-place-star-map")
}

pub struct Engine {
    kernel: spk::Kernel,
    catalog: catalog::Catalog,
}
pub struct Sky {
    pub positions: BTreeMap<&'static str, Point>,
    pub visible: BTreeMap<&'static str, [f64; 2]>,
    pub light: &'static str,
    pub polar: &'static str,
    pub phase: f64,
    pub moon: &'static str,
    pub fraction: f64,
    pub angle: f64,
    pub lunar_shape: Vec<[f64; 2]>,
    pub chart: Chart,
}
impl Engine {
    pub fn open(cache: &Path, ephemeris: Option<&Path>) -> Result<Self> {
        let kernel = spk::Kernel::open(ephemeris.unwrap_or(&cache.join("skyfield/de440s.bsp")))?;
        let catalog = catalog::Catalog::read(cache)?;
        Ok(Self { kernel, catalog })
    }
    pub fn star_count(&self) -> usize {
        self.catalog.len()
    }
    pub fn compute(&self, event: &Civil, lat: f64, lon: f64) -> Result<Sky> {
        ensure!(
            (-90.0..=90.0).contains(&lat) && (-180.0..=180.0).contains(&lon),
            "coordinates out of range"
        );
        let utc = chrono::DateTime::from_timestamp(event.utc, 0)
            .ok_or_else(|| anyhow::anyhow!("invalid UTC timestamp"))?;
        ensure!(
            (1550..=2650).contains(&chrono::Datelike::year(&utc)),
            "UTC year outside 1550–2650"
        );
        let f = Frame::new(event.utc as f64, lat, lon);
        let k = &self.kernel;
        let obs = Observer::new(k, &f, true)?;
        let mut positions = BTreeMap::new();
        let mut visible = BTreeMap::new();
        let mut fraction = 0.;
        for (name, id) in [
            ("Moon", 301),
            ("Sun", 10),
            ("Mercury", 199),
            ("Venus", 299),
            ("Mars", if k.has(499) { 499 } else { 4 }),
            ("Jupiter", 5),
            ("Saturn", 6),
        ] {
            let p = obs.body(k, f.et, id)?;
            if id == 301 {
                fraction = 0.5 * (1. + dot(unit(p), unit(sub(p, obs.sun))).clamp(-1., 1.));
            }
            let point = Point::new(f.local, p);
            positions.insert(name, point);
            if point.alt >= 0. {
                visible.insert(name, point.xy);
            }
        }
        let light = reading::sunlight(positions["Sun"].alt);
        let angle = reading::limb_angle(positions["Moon"], positions["Sun"]);
        let phase = reading::moon_phase(k, &f)?;
        let polar = reading::polar_day(k, lat, lon, event.day)?;
        Ok(Sky {
            positions,
            visible,
            phase,
            moon: reading::phase_name(phase),
            fraction,
            angle,
            polar,
            light,
            lunar_shape: reading::lunar_shape(fraction, angle),
            chart: self.catalog.project(&obs, &f),
        })
    }
}
mod cache;
mod cities;
pub use cache::{CacheSpec, DataCache, SPECS};
pub use cities::search;
mod random;
mod render;
mod tables;
mod texture;
pub use render::{DESIGN, EDITIONS, PALETTES, Project, StudioEngine};
