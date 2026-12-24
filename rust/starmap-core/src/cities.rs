use serde_json::{Value, json};
use std::sync::LazyLock;
use unicode_normalization::{UnicodeNormalization, char::canonical_combining_class};

fn norm(text: &str) -> String {
    text.nfkd()
        .filter(|&c| canonical_combining_class(c) == 0)
        .map(|c| {
            if ",，·•/|()（）-".contains(c) {
                ' '
            } else {
                c
            }
        })
        .collect::<String>()
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .to_lowercase()
        .replace('ß', "ss")
}
fn strip(s: &str) -> &str {
    for suffix in [
        "特别行政区",
        "自治区",
        "特别市",
        "市",
        "省",
        "县",
        "府",
        "都",
    ] {
        if let Some(t) = s.strip_suffix(suffix) {
            return if t.chars().count() >= 2 { t } else { s };
        }
    }
    s
}
static DATA: LazyLock<Value> = LazyLock::new(|| {
    serde_json::from_str(include_str!(
        "../../../time_place_star_map/studio/cities.json"
    ))
    .unwrap()
});

pub fn search(query: &str, limit: usize) -> Vec<Value> {
    let q = norm(query);
    if q.is_empty() {
        return vec![];
    }
    let tokens: Vec<_> = q.split_whitespace().collect();
    let mut matches = vec![];
    for c in DATA["cities"].as_array().unwrap() {
        let get = |key: &str| c[key].as_str().unwrap_or_default();
        let fields = [
            "zh",
            "en",
            "admin_zh",
            "admin_en",
            "country_zh",
            "country_en",
        ]
        .map(|k| norm(get(k)));
        let [zh, _, admin, _, country, _] = &fields;
        let mut names = fields[..2].to_vec();
        names.extend(
            c["aliases"]
                .as_array()
                .into_iter()
                .flatten()
                .filter_map(Value::as_str)
                .map(norm),
        );
        if !admin.is_empty() && (admin.starts_with(zh) || strip(admin) == zh) {
            names.push(admin.clone())
        }
        let compound = [country, admin, strip(admin)].map(|s| format!("{s}{zh}"));
        let context = format!("{} {}", fields.join(" "), names[2..].join(" "));
        let exact = |n: &String| n == &q || n == strip(&q);
        let contains = |t: &str, s: &str| s.contains(t) || s.contains(strip(t));
        let rank = if names[..2].iter().any(exact) {
            0
        } else if names[2..].iter().chain(&compound).any(exact) {
            1
        } else if tokens.len() > 1
            && tokens.iter().all(|t| contains(t, &context))
            && tokens.iter().any(|t| names.iter().any(|s| contains(t, s)))
        {
            2
        } else if strip(&q).chars().count() >= 2
            && names
                .iter()
                .any(|s| s.starts_with(&q) || s.starts_with(strip(&q)))
        {
            3
        } else {
            continue;
        };
        let display = |keys: [&str; 3]| {
            let [city, a, b] = keys.map(get);
            std::iter::once(city)
                .chain([a, b].into_iter().filter(|&v| !v.is_empty() && v != city))
                .collect::<Vec<_>>()
                .join(", ")
        };
        matches.push((rank,json!({
            "display_name":format!("{} ({})",display(["zh","admin_zh","country_zh"]),display(["en","admin_en","country_en"])),
            "latitude":c["lat"],"longitude":c["lon"],"timezone":c["tz"],"place_id":format!("offline:{}",get("id")),
            "address":{"city":get("en"),"city_zh":get("zh"),"admin":get("admin_en"),"admin_zh":get("admin_zh"),"country":get("country_en"),"country_zh":get("country_zh")},"source":"OfflineCities"
        })));
    }
    matches.sort_by_key(|v| v.0);
    matches.into_iter().take(limit).map(|v| v.1).collect()
}
