//! Earth orientation. Active rotations act on column vectors.
use crate::math::*;
use crate::spk::State;
use std::f64::consts::{PI, TAU};

pub const AS: f64 = PI / 648000.;
const LEAPS: [i64; 27] = include!("../data/leaps.txt");
const NUT: [[i32; 11]; 77] = include!("../data/nutation.txt");
const CURVE: [[f64; 6]; 47] = include!("../data/splines.txt");
const DAILY: &[u8] = include_bytes!("../data/delta_t.bin");

fn delta_t(jd: f64) -> f64 {
    let row = |i: usize| {
        let p = i * 16;
        (
            f64::from_le_bytes(DAILY[p..p + 8].try_into().unwrap()),
            f64::from_le_bytes(DAILY[p + 8..p + 16].try_into().unwrap()),
        )
    };
    let n = DAILY.len() / 16;
    if jd >= row(0).0 && jd <= row(n - 1).0 {
        let mut lo = 0;
        let mut hi = n - 1;
        while hi > lo + 1 {
            let i = (lo + hi) / 2;
            if row(i).0 <= jd {
                lo = i;
            } else {
                hi = i;
            }
        }
        let (x, y) = row(lo);
        let (u, v) = row(hi);
        return y + (v - y) * (jd - x) / (u - x);
    }
    let year = (jd - 1721045.) / 365.25;
    let [l, r, a, b, c, d] = CURVE[CURVE.partition_point(|row| row[0] <= year) - 1];
    let x = (year - l) / (r - l);
    ((a * x + b) * x + c) * x + d
}

fn nutation(t: f64) -> (f64, f64, f64) {
    // IAU 2000B, linear Delaunay arguments, amplitudes in 0.1 microarcsec.
    let args = [
        (485868.249036, 1717915923.2178),
        (1287104.79305, 129596581.0481),
        (335779.526232, 1739527262.8478),
        (1072260.70369, 1602961601.2090),
        (450160.398036, -6962890.5431),
    ]
    .map(|(a, b)| (a + b * t) * AS);
    let (mut psi, mut eps) = (-1350., 3880.);
    for row in &NUT {
        let arg: f64 = (0..5).map(|i| args[i] * row[i] as f64).sum();
        let (s, c) = arg.sin_cos();
        psi += (row[5] as f64 + t * row[6] as f64) * s + row[7] as f64 * c;
        eps += (row[8] as f64 + t * row[9] as f64) * c + row[10] as f64 * s;
    }
    (psi * 1e-7 * AS, eps * 1e-7 * AS, args[4])
}
fn tdb_minus_tt(t: f64) -> f64 {
    // USNO Circular 179, eq. 2.6, seconds.
    [
        (1657., 628.3076, 6.2401),
        (22., 575.3385, 4.2970),
        (14., 1256.6152, 6.1969),
        (5., 606.9777, 4.0212),
        (5., 52.9691, 0.4444),
        (2., 21.3299, 5.5431),
        (10. * t, 628.3076, 4.2490),
    ]
    .into_iter()
    .map(|(a, b, c)| a * 1e-6 * (b * t + c).sin())
    .sum()
}

pub struct Frame {
    pub et: f64,
    pub latitude: f64,
    pub local: M,
    pub ecliptic: M,
    pub station: State,
}
impl Frame {
    pub fn new(utc: f64, lat: f64, lon: f64) -> Self {
        let tt = utc - 946728000. + 42.184 + LEAPS.partition_point(|&v| v as f64 <= utc) as f64;
        let t = tt / (86400. * 36525.);
        let et = tt + tdb_minus_tt(t);
        let ut1 = (tt - delta_t(2451545. + tt / 86400.)) / 86400.;
        let era = TAU * (0.779057273264 + ut1.fract() + 0.00273781191135448 * ut1).fract();
        // IAU 2006 four-angle precession, with IERS frame bias.
        let bias = [
            [1., -0.01460 * AS, 0.016617 * AS],
            [0.01460 * AS, 1., 0.0068192 * AS],
            [-0.016617 * AS, -0.0068192 * AS, 1.],
        ];
        let p = t
            * (5038.481507
                + t * (-1.0790069 + t * (-0.00114045 + t * (0.000132851 - 0.0000000951 * t))))
            * AS;
        let w = (84381.406
            + t * (-0.025754
                + t * (0.0512623 + t * (-0.00772503 + t * (-0.000000467 + 0.0000003337 * t)))))
            * AS;
        let chi = t
            * (10.556403
                + t * (-2.3814292 + t * (-0.00121197 + t * (0.000170663 - 0.000000056 * t))))
            * AS;
        let pre = mm(
            rz(-chi),
            mm(rx(w), mm(rz(p), mm(rx(-84381.406 * AS), bias))),
        );
        let eps = (84381.406
            + t * (-46.836769
                + t * (-0.0001831 + t * (0.00200340 + t * (-0.000000576 - 0.0000000434 * t)))))
            * AS;
        let (dp, de, node) = nutation(t);
        let ecliptic = mm(rz(dp), mm(rx(-eps), pre));
        let true_eq = mm(rx(eps + de), ecliptic);
        let gmst_offset = (0.014506
            + t * (4612.156534
                + t * (1.3915817 + t * (-0.00000044 + t * (-0.000029956 - 0.0000000368 * t)))))
            * AS;
        let eqeq = dp * eps.cos() + AS * (0.00264 * node.sin() + 0.000063 * (2. * node).sin());
        let cirs = mm(rz(-gmst_offset - eqeq), true_eq);
        let itrs = mm(rz(-era), cirs); // TIRS = ITRS with no polar motion table.
        let (s, c) = lat.to_radians().sin_cos();
        let (u, v) = lon.to_radians().sin_cos();
        let local = mm([[-s * v, -s * u, c], [-u, v, 0.], [c * v, c * u, s]], itrs); // north, east, up
        let f = 1. / 298.257223563;
        let e2 = f * (2. - f);
        let n = 6378.137 / (1. - e2 * s * s).sqrt();
        let pos = [n * c * v, n * c * u, n * (1. - e2) * s];
        let vel = scale([-pos[1], pos[0], 0.], 7.2921150e-5);
        let inv = transpose(itrs);
        let station = State {
            pos: mv(inv, pos),
            vel: mv(inv, vel),
        };
        Self {
            et,
            latitude: lat.to_radians(),
            local,
            ecliptic,
            station,
        }
    }
}
