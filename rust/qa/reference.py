"""Run from the repository root with v1.9's environment. Comparison only."""
from pathlib import Path
import json
from time_place_star_map.export import generate

out = Path("build/m1/python")
out.mkdir(parents=True, exist_ok=True)
project = json.loads(Path("rust/qa/sydney.json").read_text())
for name in ("museum", "editorial", "celestial", "celestial-pine", "archive"):
    edition, _, palette = name.partition("-")
    project["config"]["studio"].update(edition=edition, palette=palette or "original")
    for fmt, data in generate(project, ("svg", "png", "pdf"), lookup=False).items():
        (out / f"{name}.{fmt}").write_bytes(data)
    print(name, flush=True)
