use crate::{
    frames::Frame,
    math::*,
    spk::{Kernel, State},
};
use anyhow::{Result, bail};

const C: f64 = 299792.458;
pub const AU: f64 = 149597870.7;
pub struct Observer {
    pub state: State,
    pub sun: V,
    station: V,
    masses: [(State, f64); 3],
}
impl Observer {
    pub fn new(k: &Kernel, f: &Frame, topocentric: bool) -> Result<Self> {
        let earth = k.state(399, f.et)?;
        let site = if topocentric {
            f.station
        } else {
            State::default()
        };
        let state = State {
            pos: add(earth.pos, site.pos),
            vel: add(earth.vel, site.vel),
        };
        let sun = k.state(10, f.et)?;
        Ok(Self {
            state,
            station: site.pos,
            sun: sub(sun.pos, state.pos),
            masses: [
                (sun, 1.),
                (k.state(5, f.et)?, 1047.3486),
                (k.state(6, f.et)?, 3497.898),
            ],
        })
    }
    pub fn body(&self, k: &Kernel, et: f64, id: i32) -> Result<V> {
        let mut delay = 0.;
        for _ in 0..10 {
            let p = sub(k.state(id, et - delay)?.pos, self.state.pos);
            let next = norm(p) / C;
            if (next - delay).abs() < 1e-7 {
                return Ok(self.apparent(p));
            }
            delay = next;
        }
        bail!("light time did not converge for {id}")
    }
    pub fn apparent(&self, mut p: V) -> V {
        let distance = norm(p);
        // First-order propagation of each mass to closest ray approach.
        for (mass, ratio) in self.masses {
            let e = sub(self.state.pos, mass.pos);
            let back = (-dot(p, e) / distance).clamp(0., distance) / C;
            p = deflect(p, add(e, scale(mass.vel, back)), ratio);
        }
        let r = norm(self.station);
        if r > 0. && dot(p, self.station) > -0.309016994375 * r * distance {
            p = deflect(p, self.station, 332946.050895);
        }
        // Lorentz aberration from barycentric orbital + diurnal velocity.
        let beta = scale(self.state.vel, 1. / C);
        let inv_gamma = (1. - dot(beta, beta)).sqrt();
        let u = dot(p, beta) / distance;
        scale(
            add(
                scale(p, inv_gamma),
                scale(beta, distance * (1. + u / (1. + inv_gamma))),
            ),
            1. / (1. + u),
        )
    }
}
fn deflect(p: V, e: V, mass_ratio: f64) -> V {
    let (a, b) = (unit(p), unit(e));
    let ab = dot(a, b);
    if ab.abs() > 0.99999999999 {
        return p;
    }
    let q = unit(add(p, e));
    let factor = 2.95325008 * norm(p) / (norm(e) * mass_ratio * (1. + dot(q, b)));
    if factor.is_finite() {
        add(p, scale(sub(scale(b, dot(a, q)), scale(q, ab)), factor))
    } else {
        p
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Point {
    pub alt: f64,
    pub az: f64,
    pub xy: [f64; 2],
}
pub fn sky_project(alt: f64, az: f64) -> [f64; 2] {
    let r = (90. - alt) / 90.;
    let (s, c) = az.to_radians().sin_cos();
    [-r * s, r * c]
}
impl Point {
    pub fn new(local: M, p: V) -> Self {
        let [n, e, u] = mv(local, p);
        let alt = u.atan2(n.hypot(e)).to_degrees();
        let az = e.atan2(n).to_degrees().rem_euclid(360.);
        let [x, y] = sky_project(alt, az);
        Self {
            alt,
            az,
            xy: [x, -y],
        }
    }
}
