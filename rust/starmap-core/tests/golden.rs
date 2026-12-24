use serde_json::Value;
use starmap_core::{civil::parse_local_datetime, *};
use std::collections::BTreeMap;
fn num(v: &Value) -> f64 {
    v.as_f64().unwrap()
}
fn xy(p: [f64; 2], v: &Value) -> f64 {
    let err = (p[0] - num(&v[0])).hypot(p[1] - num(&v[1]));
    assert!(err.is_finite());
    err
}
fn delta(a: f64, b: f64) -> f64 {
    ((a - b + 180.).rem_euclid(360.) - 180.).abs()
}
#[test]
fn projected_sky() {
    let engine = Engine::open(&default_cache(), None).unwrap();
    assert_eq!(engine.star_count(), 117955);
    let refs: Value = serde_json::from_reader(flate2::read::GzDecoder::new(
        &include_bytes!("../golden/sky_cases.json.gz")[..],
    ))
    .unwrap();
    let mut total = 0;
    let mut valid = 0;
    let mut mismatches = 0;
    let mut planets = BTreeMap::<String, (f64, f64)>::new();
    let mut worst = [0.0_f64; 8];
    for c in refs["cases"].as_array().unwrap() {
        let id = c["id"].as_str().unwrap();
        if id == "LondonGap" {
            continue;
        } // rejection tested in civil.rs
        let civil = parse_local_datetime(
            c["date"].as_str().unwrap(),
            c["time"].as_str().unwrap(),
            c["zone"].as_str().unwrap(),
            c["fold"].as_u64().map(|v| v as u8),
            None,
        )
        .unwrap();
        let result = engine
            .compute(&civil, num(&c["lat"]), num(&c["lon"]))
            .unwrap();
        let sky = &c["sky"];
        assert_eq!(result.light, sky["light"], "{id}");
        assert_eq!(result.polar, sky["polar"], "{id}");
        assert_eq!(result.moon, sky["moon"], "{id}");
        assert_eq!(
            Vec::from_iter(result.visible.keys().copied()),
            c["visible"]
                .as_array()
                .unwrap()
                .iter()
                .map(|v| v.as_str().unwrap())
                .collect::<Vec<_>>(),
            "{id}"
        );
        let mut body = 0.0_f64;
        assert_eq!(result.positions.len(), 7);
        for (name, p) in &result.positions {
            let v = &sky["positions"][name];
            let alt = (p.alt - num(&v[0])).abs();
            let az = delta(p.az, num(&v[1]));
            assert!(alt.is_finite() && az.is_finite());
            let pair = planets.entry(name.to_string()).or_default();
            *pair = (pair.0.max(alt), pair.1.max(az));
            body = body.max(alt).max(az);
        }
        let chart = &result.chart;
        assert!(chart.stars.windows(2).all(|v| v[0].mag >= v[1].mag));
        let mut gold = BTreeMap::new();
        for row in c["stars"].as_array().unwrap() {
            let hip = row[0].as_u64().unwrap() as u32;
            assert!(gold.insert(hip, row).is_none());
        }
        let n = gold.len();
        let mut diff = 0;
        let mut star = 0.0_f64;
        for s in &chart.stars {
            assert!(s.point.alt >= 0. && s.mag <= 6.5);
            if let Some(row) = gold.remove(&s.hip) {
                let error = (s.point.xy[0] - num(&row[1])).hypot(s.point.xy[1] - num(&row[2]));
                assert!(error.is_finite());
                star = star.max(error);
                total += 1;
            } else {
                println!("{id} Rust only HIP {} alt {}", s.hip, s.point.alt);
                assert!(s.point.alt.abs() < 0.005);
                diff += 1;
            }
        }
        for (hip, row) in gold {
            println!("{id} reference only HIP {hip} alt {}", num(&row[3]));
            assert!(num(&row[3]).abs() < 0.005);
            diff += 1;
        }
        assert!(n.abs_diff(chart.stars.len()) <= 2 && diff <= 2, "{id}");
        mismatches += diff;
        let mut pole = 0.0_f64;
        for i in 0..3 {
            assert!(chart.pole[i].is_finite());
            pole = pole.max((chart.pole[i] - num(&c["pole"][i])).abs());
        }
        if id == "Sydney" {
            assert_eq!(
                c["pole"],
                serde_json::json!([0.770102944, -0.626666909, 0.11931086])
            );
            println!("Sydney pole {:?}", chart.pole);
        }
        let mut lines = 0.0_f64;
        assert_eq!(
            chart.segments.len(),
            c["lines"].as_array().unwrap().len(),
            "{id}"
        );
        for (i, line) in chart.segments.iter().enumerate() {
            for (j, p) in line.iter().enumerate() {
                lines = lines.max(xy(*p, &c["lines"][i][j]));
            }
        }
        assert_eq!(
            chart.centres.len(),
            c["centres"].as_object().unwrap().len(),
            "{id}"
        );
        let mut centres = 0.0_f64;
        for (key, p) in &chart.centres {
            centres = centres.max(xy(*p, &c["centres"][key]));
        }
        let mut ecl = 0.0_f64;
        assert_eq!(chart.ecliptic.len(), 5000);
        assert_eq!(c["ecliptic"].as_array().unwrap().len(), 5000);
        for (i, p) in chart.ecliptic.iter().enumerate() {
            ecl = ecl.max(xy(p.xy, &c["ecliptic"][i]));
        }
        let errors = [
            body,
            star,
            pole,
            lines,
            centres,
            ecl,
            delta(result.phase, num(&sky["phase"])),
            (result.fraction - num(&sky["fraction"])).abs(),
        ];
        for (w, e) in worst.iter_mut().zip(errors) {
            assert!(e.is_finite());
            *w = w.max(e);
        }
        println!(
            "{id:14} {n} diff {diff} body {body:.9} star {star:.4e} pole {pole:.4e} lines {lines:.3e} centres {centres:.3e} ecl {ecl:.3e}"
        );
        valid += 1;
    }
    println!("matched {total} stars, differences {mismatches}, maxima {worst:?}\n{planets:?}");
    assert_eq!(valid, 17);
    assert!(worst[0] <= 0.002);
    assert!(worst[1..6].iter().all(|&x| x <= 1e-4));
}
