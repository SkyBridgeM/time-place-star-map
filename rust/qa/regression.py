"""Black-box QA only. Run from repository root. No scene data enters export."""
import base64
import io
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageStat
from pypdf import PdfReader

ROOT = Path("build/m1")
OUT = ROOT / "rust"
BIN = Path("rust/target/release/starmap-cli")
LEGACY = ["museum", "editorial", "celestial", "celestial-pine", "archive"]
NEW = ["folio", "folio-blue", "oriental", "oriental-en", "horizon",
       "horizon-sunset", "meridian", "meridian-gold"]
SAMPLE = Path("rust/qa/sydney.json")


def export(name):
    edition, _, palette = name.partition("-")
    src = SAMPLE
    if palette == "en":
        doc = json.loads(SAMPLE.read_text())
        cfg = doc["config"]
        cfg["event"]["place"] = "Sydney"
        cfg["studio"]["language"] = "en"
        cfg["display_metadata"].update(
            title="Under One Sky", custom_message="May the stars always guide you home."
        )
        src = ROOT / "english.starmap"
        src.write_text(json.dumps(doc))
        palette = ""
    for fmt in ["pdf", "svg", "png"]:
        subprocess.run([BIN, "export", src, "--edition", edition, "--palette",
                        palette or "original", "--format", fmt, "--out", OUT / f"{name}.{fmt}"],
                       check=True)


def jpeg(raw):
    with Image.open(io.BytesIO(raw)) as im:
        assert im.format == "JPEG" and im.size == (5050, 5050)
        assert len(im.layer) == 3 and all(h == v == 1 for _, h, v, _ in im.layer)
        im.verify()


def inspect_files(directory, name):
    root = ET.parse(directory / f"{name}.svg").getroot()
    assert [root.get(k) for k in ["width", "height", "viewBox"]] == ["426mm", "600mm", "0 0 426 600"]
    assert not root.findall(".//{*}text") and root.findall(".//{*}path")
    images = root.findall(".//{*}image")
    milky_way = name.startswith("celestial")
    expected = 1 if milky_way else 5 if name == "museum" else 0
    assert len(images) == expected
    if milky_way:
        stream = base64.b64decode(images[0].get("href").split(",", 1)[1], validate=True)
        jpeg(stream)
    with Image.open(directory / f"{name}.png") as im:
        assert im.size == (2828, 4000) and im.format == "PNG"
        im.verify()
    doc = PdfReader(directory / f"{name}.pdf", strict=True)
    assert len(doc.pages) == 2 and doc.trailer["/Root"]["/ViewerPreferences"]["/PrintScaling"] == "/None"
    err = 0.
    for i, page in enumerate(doc.pages):
        for key, box in [("/MediaBox", [0, 0, 426, 600]), ("/BleedBox", [0, 0, 426, 600]),
                         ("/TrimBox", [3, 3, 423, 597])]:
            err = max(err, *(abs(float(t) * 25.4 / 72 - b) for t, b in zip(page[key], box, strict=True)))
        assert err < 0.02
        res = page["/Resources"]
        assert "/Font" not in res
        objects = list(res.get("/XObject", {}).values())
        assert len(objects) == (0 if i else expected)
        for ref in objects:
            obj = ref.get_object()
            if milky_way:
                assert obj["/Filter"] == "/DCTDecode" and obj.get_data() == stream
                jpeg(obj.get_data())
            else:
                assert obj["/SMask"]["/ColorSpace"] == "/DeviceGray"
    circles = root.findall(".//{*}circle")
    return dict(name=name, images=len(images), circles=len(circles), mm_error=err)


def check(name):
    result = inspect_files(OUT, name)
    if name in LEGACY:
        circles = ET.parse(OUT / f"{name}.svg").getroot().findall(".//{*}circle")
        baseline = ET.parse(ROOT / "python" / f"{name}.svg").getroot()
        ref = baseline.findall(".//{*}circle")
        assert len(circles) == len(ref), (len(circles), len(ref))
        def points(dots):
            return sorted(tuple(round(float(e.get(k)), 3) for k in ["cx", "cy", "r"]) for e in dots)
        a, b = points(circles), points(ref)
        set_b = set(b)
        result["same_dots_0.001mm"] = len(set(a) & set(b))
        # Ignore draw-order differences among stars of identical magnitude.
        for dot in a:
            if dot not in set_b:
                assert any(max(abs(x-y) for x,y in zip(dot, t)) <= 0.0011 for t in b), dot
        for i in (1, 2):
            path = Path("build/m1-previews/legacy") / f"{name}-page{i}.png"
            with Image.open(path) as pair:
                w = (pair.width - 12) // 2
                left = pair.crop((0, 44, w, pair.height)).convert("RGB")
                right = pair.crop((w + 12, 44, pair.width, pair.height)).convert("RGB")
                result[f"page{i}_mae"] = sum(ImageStat.Stat(ImageChops.difference(left, right)).mean) / 3
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for case in sys.argv[2:] or LEGACY + NEW:
        if sys.argv[1] == "export":
            print(case, flush=True)
            export(case)
        elif sys.argv[1] == "check":
            check(case)
        else:
            raise ValueError("export or check")
