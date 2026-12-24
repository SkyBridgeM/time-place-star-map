use serde_json::Value;
use starmap_core::civil::*;
#[test]
fn locations_and_dates() {
    let refs: Value = serde_json::from_reader(flate2::read::GzDecoder::new(
        &include_bytes!("../golden/sky_cases.json.gz")[..],
    ))
    .unwrap();
    for c in refs["cases"].as_array().unwrap() {
        let lat = c["lat"].as_f64().unwrap();
        let lon = c["lon"].as_f64().unwrap();
        let zone = resolve_timezone(lat, lon, None).unwrap();
        println!("{} {zone}", c["id"]);
        assert_eq!(zone, c["zone"]);
        let r = parse_local_datetime(
            c["date"].as_str().unwrap(),
            c["time"].as_str().unwrap(),
            &zone,
            c["fold"].as_u64().map(|v| v as u8),
            None,
        );
        if c["id"] == "LondonGap" {
            assert!(r.unwrap_err().to_string().contains("nonexistent"));
            continue;
        }
        let d = r.unwrap();
        assert_eq!(d.utc, c["utc"].as_i64().unwrap());
        assert_eq!(d.fold, c["fold"].as_u64().unwrap_or(0) as u8);
    }
}
#[test]
fn clock_changes() {
    let london =
        |fold, off| parse_local_datetime("2024-10-27", "01:30", "Europe/London", fold, off);
    assert!(
        london(None, None)
            .unwrap_err()
            .to_string()
            .contains("ambiguous")
    );
    for (i, off) in [(0, "+01:00"), (1, "-00:00")] {
        let a = london(None, Some(off)).unwrap();
        assert_eq!(a.fold, i);
        assert_eq!(a.utc, london(Some(i), None).unwrap().utc);
        assert!(london(Some(1 - i), Some(off)).is_err());
        assert!(
            parse_local_datetime("2024-03-31", "01:30", "Europe/London", Some(i), None).is_err()
        );
    }
    for off in ["+02:00", "+24:00", "-10:60", "01:00", "-0:00", "+01:00:00"] {
        assert!(london(None, Some(off)).is_err());
    }
    assert!(london(Some(2), None).is_err());
    assert!(parse_local_datetime("2024-02-29", "00:00", "UTC", None, Some("+01:00")).is_err());
    assert!(parse_local_datetime("2024-02-29", "00:00", "UTC", Some(1), Some("+00:00")).is_ok());
    assert!(parse_local_datetime("2023-02-29", "00:00", "UTC", None, None).is_err());
    assert!(parse_local_datetime("2024-01-01", "23:59:60", "UTC", None, None).is_err());
    for (lat, lon) in [(95., 0.), (0., 190.), (f64::NAN, 10.)] {
        assert!(timezone_at(lat, lon).is_none());
        assert!(resolve_timezone(lat, lon, None).is_err());
        assert_eq!(
            resolve_timezone(lat, lon, Some("Asia/Shanghai")).unwrap(),
            "Asia/Shanghai"
        );
    }
    assert!(resolve_timezone(0., 0., Some("Bad/Zone")).is_err());
}
#[test]
fn non_hour_dst_and_historical_offsets() {
    let time = |fold| {
        parse_local_datetime(
            "2024-04-07",
            "01:45",
            "Australia/Lord_Howe",
            Some(fold),
            None,
        )
        .unwrap()
    };
    assert_eq!(time(1).utc - time(0).utc, 1800);
    assert!(
        parse_local_datetime("2024-10-06", "02:15", "Australia/Lord_Howe", None, None).is_err()
    );
    assert!(
        parse_local_datetime("1860-06-15", "20:00", "Asia/Shanghai", None, Some("+08:05")).is_err()
    );
    for (month, off) in [("01", "+11:00"), ("07", "+10:00")] {
        assert!(
            parse_local_datetime(
                &format!("2099-{month}-01"),
                "12:00",
                "Australia/Sydney",
                None,
                Some(off)
            )
            .is_ok()
        );
    }
}

#[test]
fn embedded_database_includes_all_city_zones() {
    let data: Value = serde_json::from_str(include_str!(
        "../../../time_place_star_map/studio/cities.json"
    ))
    .unwrap();
    for c in data["cities"].as_array().unwrap() {
        parse_local_datetime("2024-01-15", "12:00", c["tz"].as_str().unwrap(), None, None).unwrap();
    }
}
