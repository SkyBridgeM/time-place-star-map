use starmap_core::{civil::parse_local_datetime, reading::*, *};
use std::{f64::consts::PI, sync::OnceLock};
fn utc(date: &str, time: &str, lat: f64, lon: f64) -> Sky {
    static ENGINE: OnceLock<Engine> = OnceLock::new();
    let engine = ENGINE.get_or_init(|| Engine::open(&default_cache(), None).unwrap());
    let event = parse_local_datetime(date, time, "UTC", None, None).unwrap();
    engine.compute(&event, lat, lon).unwrap()
}
fn delta(a: f64, b: f64) -> f64 {
    ((a - b + 180.).rem_euclid(360.) - 180.).abs()
}

#[test]
fn horizons_airless_and_limb() {
    for (date, time, lat, lon, moon, sun, pct) in [
        (
            "2024-01-18",
            "12:00",
            31.23,
            121.47,
            [57.135738, 242.856722],
            [-34.701448, 265.393468],
            53.43135,
        ),
        (
            "2024-01-03",
            "21:00",
            -33.87,
            151.21,
            [53.645392, 325.035013],
            [24.546471, 101.926005],
            53.08856,
        ),
    ] {
        let sky = utc(date, time, lat, lon);
        for (key, [alt, az]) in [("Moon", moon), ("Sun", sun)] {
            let p = sky.positions[key];
            println!(
                "{date} {key} alt/az errors {:.9} {:.9}",
                (p.alt - alt).abs(),
                delta(p.az, az)
            );
            assert!((p.alt - alt).abs() <= 0.001 && delta(p.az, az) <= 0.001);
        }
        // Independent finite step on the sphere, using Horizons coordinates.
        let vector = |[h, a]: [f64; 2]| {
            let (sh, ch) = h.to_radians().sin_cos();
            let (sa, ca) = a.to_radians().sin_cos();
            [ch * ca, ch * sa, sh]
        };
        let project = |[n, e, u]: [f64; 3]| {
            let r = 1. - u.atan2(n.hypot(e)) * 2. / PI;
            [-r * e / n.hypot(e), -r * n / n.hypot(e)]
        };
        let m = vector(moon);
        let s = vector(sun);
        let [x, y] = project(m);
        let [xx, yy] = project(std::array::from_fn(|i| m[i] + 1e-6 * s[i]));
        let angle = (yy - y).atan2(xx - x).to_degrees();
        println!(
            "{date} pct error {:.9} limb error {:.9}",
            (100. * sky.fraction - pct).abs(),
            delta(sky.angle, angle)
        );
        assert!((100. * sky.fraction - pct).abs() <= 0.01 && delta(sky.angle, angle) <= 0.005);
        let p = sky.lunar_shape[48];
        assert!(p[0] * (xx - x) + p[1] * (yy - y) > 0.);
    }
}
#[test]
fn astropixels() {
    for (date, time, angle, name) in [
        ("2024-01-04", "03:30", 270., "下弦月"),
        ("2024-01-11", "11:57", 0., "新月"),
        ("2024-01-18", "03:53", 90., "上弦月"),
        ("2024-01-25", "17:54", 180., "满月"),
    ] {
        let sky = utc(date, time, 31.23, 121.47);
        println!(
            "{date} phase {} error {:.9}",
            sky.phase,
            delta(sky.phase, angle)
        );
        assert!(delta(sky.phase, angle) < 0.01);
        assert_eq!(sky.moon, name);
    }
}
#[test]
fn polar() {
    let sky = utc("2024-12-21", "11:00", 78., 15.);
    assert_eq!((sky.light, sky.polar), ("航海晨昏", "极夜"));
    for (lat, expected) in [(78., "极昼"), (-78., "极夜")] {
        assert_eq!(utc("2024-06-21", "00:00", lat, 15.).polar, expected);
    }
}
#[test]
fn bins_and_shape() {
    assert_eq!(
        [0., -0.001, -6., -6.001, -12., -12.001, -18., -18.001].map(sunlight),
        [
            "白昼",
            "民用晨昏",
            "民用晨昏",
            "航海晨昏",
            "航海晨昏",
            "天文晨昏",
            "天文晨昏",
            "夜间"
        ]
    );
    assert_eq!(
        [0., 45., 90., 135., 180., 225., 270., 315.].map(phase_name),
        [
            "新月",
            "蛾眉月",
            "上弦月",
            "盈凸月",
            "满月",
            "亏凸月",
            "下弦月",
            "残月"
        ]
    );
    assert_eq!(
        [359.99, 6., 6.001, 83.999, 84.].map(phase_name),
        ["新月", "新月", "蛾眉月", "蛾眉月", "上弦月"]
    );
    for f in [0., 0.05, 0.5, 0.78, 1.] {
        let p = lunar_shape(f, -73.);
        assert_eq!(p.len(), 194);
        let area = p
            .iter()
            .zip(p.iter().cycle().skip(1))
            .map(|(a, b)| a[0] * b[1] - b[0] * a[1])
            .sum::<f64>()
            .abs()
            / (2. * PI);
        println!("fraction {f} area error {:.9}", (area - f).abs());
        assert!((area - f).abs() <= 0.0002);
    }
}

#[test]
fn equator_arc() {
    for lat in [-90., -33.86, 0., 45., 90.] {
        let chart = utc("2024-07-18", "11:00", lat, 151.21).chart;
        let arc = &chart.equator;
        for &[x, y] in arc {
            assert!(x.hypot(y) <= 1. + 1e-12)
        }
        assert!((arc[0][0] + 1.).abs() < 1e-12);
        assert!((arc[1250][1] - lat / 90.).abs() < 1e-12);
        assert!((arc[2500][0] - 1.).abs() < 1e-12);
        assert_eq!(arc.len(), if lat.abs() == 90. { 5001 } else { 2501 });
    }
}
