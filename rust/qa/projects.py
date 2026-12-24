"""Exercise existing Studio QA saves in place without changing them."""
from pathlib import Path
import json
import subprocess
from pypdf import PdfReader

cli = Path("rust/target/release/starmap-cli")
out = Path("build/m1/compat")
out.mkdir(parents=True, exist_ok=True)
for i, p in enumerate(sorted(Path("qa-output").rglob("*.starmap"))):
    src = p.read_bytes()
    doc = json.loads(src)
    if doc.get("schema_version") != "1.4":
        continue
    scene, pdf = out / "scene.json", out / f"{i}.pdf"
    subprocess.run([cli, "render", p, "--out", scene], check=True)
    assert json.loads(scene.read_bytes())["items"]
    subprocess.run([cli, "export", p, "--format", "pdf", "--out", pdf], check=True)
    assert len(PdfReader(pdf).pages) == 1 + doc["config"].get("print", {}).get("reading_page", False)
    assert src == p.read_bytes()
    print(doc["version"], p, flush=True)
