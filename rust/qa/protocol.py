"""Compare public responses to v1.9 without passing reference geometry into Rust."""
import json
from pathlib import Path
import subprocess

from time_place_star_map import astronomy, cities, fonts
from time_place_star_map.engine import StarMapEngine
from time_place_star_map.render import render

cli = Path("rust/target/release/starmap-cli")
out = Path("build/m1")
out.mkdir(parents=True, exist_ok=True)
status = json.loads(subprocess.check_output([cli, "data-status"]))
for actual, expected in [(status, astronomy.cache_status(verify_hash=True)),
                         (status["fonts"], fonts.cjk_font_status(verify_hash=True))]:
    for key, value in expected.items():
        assert actual[key] == value, key

queries = set()
for city in cities._dataset()["cities"]:
    queries.update((city["zh"], city["en"], city["zh"] + "市",
                    city["en"] + " " + city["country_en"], *city.get("aliases", [])))
for query in sorted(queries):
    hits = [c.as_dict() for c in cities.search_offline_cities(query)]
    assert json.loads(subprocess.check_output([cli, "search", query])) == hits, query
print("city queries", len(queries), flush=True)

sample = json.loads(Path("rust/qa/sydney.json").read_text())["config"]
engine = StarMapEngine()
job, scene = out / "job.json", out / "scene.json"
for edition in ["museum", "editorial", "celestial", "archive"]:
    for lang in ["classic", "zh", "en", "both"]:
        payload = dict(event=sample["event"], edition=edition, language=lang, quality="thumb",
                       heading=sample["display_metadata"]["title"],
                       message=sample["display_metadata"]["custom_message"])
        job.write_text(json.dumps(payload))
        subprocess.run([cli, "render", job, "--out", scene], check=True)
        result = json.loads(scene.read_bytes())
        ref = json.loads(json.dumps(render(engine, payload)))
        for k in ("reading", "stars", "utc", "bodies", "timezone", "offset", "offsets", "fold", "daylight"):
            assert result[k] == ref[k], (edition, lang, k)
        assert [p["key"] for p in result["plates"]] == [p["key"] for p in ref["plates"]]
        print(edition, lang, flush=True)
