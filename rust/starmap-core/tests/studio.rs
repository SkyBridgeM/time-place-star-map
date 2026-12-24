use anyhow::Result;
use serde_json::{Value, json};
use starmap_core::{DESIGN, EDITIONS, PALETTES, Project, StudioEngine, search};
const FILE: &[u8] = include_bytes!("../../qa/sydney.json");

#[test]
fn cities() {
    for (query, zone) in [
        ("上海市", "Asia/Shanghai"),
        ("中国上海", "Asia/Shanghai"),
        ("东京都", "Asia/Tokyo"),
        ("日本东京", "Asia/Tokyo"),
        ("NYC", "America/New_York"),
        ("Paris， France", "Europe/Paris"),
        ("Páris Texas", "America/Chicago"),
        ("Sydney, Australia", "Australia/Sydney"),
    ] {
        let results = search(query, 5);
        assert_eq!(results[0]["timezone"], zone, "{query}");
        assert_eq!(results[0]["source"], "OfflineCities");
        if query.contains("aris") || query.contains("Texas") {
            assert_eq!(results.len(), 1)
        }
    }
    for q in ["Paris", "悉尼", "London", "Cambridge", "Portland"] {
        let hits = search(q, 5);
        assert!(hits.len() >= 2);
        assert_ne!(hits[0]["timezone"], hits[1]["timezone"]);
        assert_eq!(hits[..1], search(q, 1));
    }
    for q in ["", " / ", "上海市静安区某小区3号楼502室"] {
        assert!(search(q, 5).is_empty())
    }
}

#[test]
fn legacy_round_trip() -> Result<()> {
    let mut v: Value = serde_json::from_slice(FILE)?;
    let table: Value = serde_json::from_str(DESIGN)?;
    v["config"]["studio"]["inks"] = json!(&table["originals"].as_array().unwrap()[..4]);
    v["config"]["studio"]["frame"] = json!({"finish":"walnut","wall":"light","mat_mm":40});
    v["config"]["event"]["utc_offset"] = json!("+10:00");
    v["config"]["event"]["display_place"] = json!("Sydney");
    let p = Project::parse(&serde_json::to_vec(&v)?)?;
    assert_eq!(serde_json::to_value(&p)?, v);
    let mut engine = StudioEngine::default();
    let scene = engine.render(&v)?;
    assert_eq!(scene["stars"], 4462);
    assert_eq!(scene["utc"], "2024-07-18T11:00:00+00:00");
    assert_eq!(scene["plates"].as_array().unwrap().len(), 5);
    assert_eq!(scene["reading"]["groups"][2][1][0][0], "大角星");
    assert!(scene["min_scale"]["寄语"].as_f64().unwrap() > 0.);
    let items = scene["items"].as_array().unwrap();
    let words = scene["word_count"].as_u64().unwrap() as usize;
    assert!(
        items[items.len() - words..]
            .iter()
            .all(|item| item[0] == "path" && item[5] == 20)
    );
    assert!(engine.export(&p, "pdf")?.starts_with(b"%PDF"));
    assert_eq!(serde_json::to_value(p)?, v);
    Ok(())
}

#[test]
fn palette_matrix() -> Result<()> {
    let table: Value = serde_json::from_str(DESIGN)?;
    let mut p = Project::parse(FILE)?;
    let mut engine = StudioEngine::default();
    for (i, edition) in EDITIONS.iter().enumerate() {
        assert_eq!(
            table["editions"][i].as_str().unwrap().to_lowercase(),
            *edition
        );
        let mode = table["paletteMode"][i].as_str().unwrap();
        assert_eq!(
            mode,
            if matches!(i, 0 | 1 | 4 | 5) {
                "light"
            } else {
                "dark"
            }
        );
        p.config_mut()["studio"]["edition"] = json!(edition);
        for (j, palette) in PALETTES.iter().enumerate() {
            p.config_mut()["studio"]["palette"] = json!(palette);
            let svg = String::from_utf8(engine.export(&p, "svg")?)?;
            let colors = if j == 0 {
                &table["originals"][i]
            } else {
                &table[if mode == "dark" { "dark" } else { "palettes" }][j - 1]
            };
            assert!(svg.contains(&format!("fill=\"#{}\"", colors[0].as_str().unwrap())));
            let tree = roxmltree::Document::parse(&svg)?;
            for element in tree.descendants().filter(|node| node.is_element()) {
                assert!(!element.has_tag_name("text"));
                for attr in element.attributes().filter(|a| a.name() != "href") {
                    assert!(!attr.value().contains("NaN"), "{edition} {palette}");
                }
            }
            assert_eq!(svg.contains("<image"), matches!(i, 0 | 2));
        }
    }
    Ok(())
}

#[test]
fn repeated_time_is_a_choice_never_an_implicit_export() -> Result<()> {
    let mut p = Project::parse(FILE)?;
    p.config_mut()["event"] = json!({"place":"London","latitude":51.5,"longitude":-0.12,"date":"2024-10-27","time":"01:30"});
    let mut engine = StudioEngine::default();
    assert_eq!(
        engine.render(p.config())?,
        json!({"offsets":{"0":"+01:00","1":"+00:00"}})
    );
    assert!(engine.export(&p, "pdf").is_err());
    p.config_mut()["event"]["fold"] = json!(1);
    assert_eq!(
        engine.render(p.config())?["utc"],
        "2024-10-27T01:30:00+00:00"
    );
    p.config_mut()["event"]["date"] = json!("2024-03-31");
    assert!(
        engine
            .render(p.config())
            .unwrap_err()
            .to_string()
            .contains("nonexistent")
    );
    Ok(())
}

#[test]
fn notes_and_switches() -> Result<()> {
    let mut engine = StudioEngine::default();
    let mut v = json!({"event":{"date":"2024-01-03","time":"08:00","timezone":"Australia/Sydney","place":"Sydney","latitude":-33.87,"longitude":151.21},"edition":"archive","options":{"sun":true}});
    for lang in ["classic", "zh", "en", "both"] {
        v["language"] = json!(lang);
        let scene = engine.render(&v)?;
        let n = &scene["reading"];
        assert_eq!(n["groups"][2][1].as_array().unwrap().len(), 3);
        assert_eq!(
            n["guidance"].as_array().unwrap().len(),
            if lang == "both" { 6 } else { 4 }
        );
        assert!(n["legend"].as_array().unwrap().iter().all(|s| {
            [&s["stroke"], &s["fill"]]
                .iter()
                .any(|x| x.as_str().unwrap().starts_with('M'))
        }));
        assert!(scene["bodies"].as_array().unwrap().contains(&json!("Sun")));
        assert!(scene["bodies"].as_array().unwrap().contains(&json!("Moon")));
        let mut off = v.clone();
        off["options"] = json!({"sun":false,"moon":false,"lines":false,"labels":false});
        let hidden = engine.render(&off)?;
        assert_eq!(
            n["legend"].as_array().unwrap().len(),
            hidden["reading"]["legend"].as_array().unwrap().len() + 4
        );
        assert_eq!(n["groups"], hidden["reading"]["groups"]);
    }
    Ok(())
}

#[test]
fn empty_cache_is_read_only() {
    let path = std::env::temp_dir().join(format!("starmap-no-cache-{}", std::process::id()));
    let mut engine = StudioEngine::new(&path);
    let status = engine.data_status();
    assert_eq!(status["missing"].as_array().unwrap().len(), 3);
    assert_eq!(status["fonts"]["missing"].as_array().unwrap().len(), 7);
    assert!(!path.exists())
}

#[test]
fn oriental_fallback_and_print_floor() -> Result<()> {
    let mut p = Project::parse(FILE)?;
    p.config_mut()["studio"]["edition"] = json!("oriental");
    let mut engine = StudioEngine::default();
    for (title, vertical) in [
        ("一二三四五六七八", true),
        ("一二三四五六七八九", false),
        ("An English Title", false),
        ("同一片星空 · One Sky", true),
    ] {
        p.config_mut()["display_metadata"]["title"] = json!(title);
        let scene = engine.render(p.config())?;
        let items = scene["items"].as_array().unwrap();
        let has_seal = items.iter().any(|i| {
            i[0] == "path" && i[1].as_str().unwrap().starts_with("M360.5 ") && i[2][0] == "#b43322"
        });
        assert_eq!(has_seal, vertical);
    }
    p.config_mut()["display_metadata"]["custom_message"] = json!("星".repeat(158) + "\n\n");
    p.config_mut()["print"]["paper_size"] = json!("A4");
    assert!(
        engine.render(p.config())?["min_scale"]["寄语"]
            .as_f64()
            .unwrap()
            > 0.5
    );
    assert!(
        engine
            .export(&p, "pdf")
            .unwrap_err()
            .to_string()
            .contains("8 pt")
    );
    Ok(())
}
