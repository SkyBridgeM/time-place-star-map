"""File-only renderer. Studio and CLI use one native drawing pipeline."""

import json
import re
from io import BytesIO
from pathlib import Path

from PIL import Image
from pypdf import PdfReader

from .engine import StarMapEngine
from .render import EDITIONS, project_config, render

PALETTES = (
    "original", "pine", "blue", "clay", "wine", "mono",
    "amber", "plum", "frost", "moss", "sunset", "gold",
)
DESIGN = json.loads(
    (Path(__file__).with_name("studio") / "design.json").read_text(encoding="utf-8")
)


def settings(cfg):
    st = cfg["studio"]
    pr = cfg.get("print", {})
    if not isinstance(pr, dict):
        raise ValueError("Expected print settings.")
    if not isinstance(pr.get("reading_page", False), bool):
        raise TypeError("Expected a boolean print.reading_page.")
    size = pr.get("paper_size", "A2")
    if size == "custom":
        w, h = float(pr["width_mm"]), float(pr["height_mm"])
        if not (180 <= w <= 800 and 0 < h <= 1200 and 0.6 <= w / h <= 0.8):
            raise ValueError(
                "Invalid custom size. Width 180–800 mm, height ≤1200 mm, ratio 0.60–0.80."
            )
        size = [w, h]
    elif size not in ("A1", "A2", "A3", "A4"):
        raise ValueError("Use A1–A4 or custom.")
    else:
        size = DESIGN["sizes"][size]
    bleed = pr.get("bleed_mm", 0)
    if bleed not in (0, 3):
        raise ValueError("Bleed must be 0 or 3 mm.")
    idx = EDITIONS.index(st["edition"])
    palette = st.get("palette", "original")
    if palette not in PALETTES:
        raise ValueError("Unknown palette.")
    colors = st.get("inks")
    if colors is not None:
        if not isinstance(colors, list):
            raise ValueError("Expected a list of inks.")
        if len(colors) == 4 and all(isinstance(c, list) for c in colors):
            colors = colors[idx]
        if len(colors) != 6 or not all(
            isinstance(v, str) and re.fullmatch("#?[0-9a-fA-F]{6}", v) for v in colors
        ):
            raise ValueError("Expected six RGB hex colours.")
        colors = [v.lstrip("#").lower() for v in colors]
    if colors is None:
        colors = (
            DESIGN["originals"][idx]
            if palette == "original"
            else DESIGN["dark" if idx >= 2 else "palettes"][PALETTES.index(palette) - 1]
        )
    return dict(id=idx, colors=colors, size=size, bleed=bleed)


def verify(data, fmt, w, h, bleed, pages=1):
    if fmt == "svg":
        from xml.etree import ElementTree

        root = ElementTree.fromstring(data)
        width, height = w + 2 * bleed, h + 2 * bleed
        if (root.get("width"), root.get("height"), root.get("viewBox")) != (
            f"{width}mm", f"{height}mm", f"0 0 {width} {height}"
        ):
            raise ValueError("Invalid SVG dimensions.")
    elif fmt == "png":
        with Image.open(BytesIO(data)) as im:
            if (
                im.format != "PNG"
                or im.height != 4000
                or abs(im.width - 4000 * w / h) > 0.51
            ):
                raise ValueError("Invalid PNG dimensions.")
            im.verify()
    else:
        doc = PdfReader(BytesIO(data))
        if len(doc.pages) != pages:
            raise ValueError("Unexpected PDF page count.")
        for page in doc.pages:
            for box, margin in (
                (page.mediabox, bleed),
                (page.bleedbox, bleed),
                (page.trimbox, 0),
            ):
                expected = (
                    bleed - margin,
                    bleed - margin,
                    w + bleed + margin,
                    h + bleed + margin,
                )
                if any(
                    abs(float(pt) * 25.4 / 72 - mm) > 0.02
                    for pt, mm in zip(box, expected)
                ):
                    raise ValueError("Unexpected PDF paper or trim dimensions.")


def encode(items, design, formats, notes=None):
    from .canvas import draw

    result = {}
    for fmt in formats:
        data = draw(items, design, DESIGN, fmt, notes)
        verify(data, fmt, *design["size"], design["bleed"], 2 if notes else 1)
        result[fmt] = data
    return result


def generate(document, formats=("png",), *, engine=None, lookup=True, online=False):
    if not formats or not set(formats) <= {"png", "pdf", "svg"}:
        raise ValueError("Choose png, svg, pdf or both.")
    cfg = project_config(document)
    design = settings(cfg)
    st = cfg["studio"]
    event = dict(cfg["event"])
    if not all(event.get(k) for k in ("date", "time", "place")):
        raise ValueError("Supply the date, local time and place.")
    engine = engine or StarMapEngine()
    if event.get("latitude") is None or event.get("longitude") is None:
        if not lookup or "config" in document:
            raise ValueError("Confirm the project coordinates before exporting.")
        loc = engine.resolve_location(event, mode="online" if online else "offline")
        event.update(
            latitude=loc.latitude,
            longitude=loc.longitude,
            timezone=event.get("timezone") or loc.timezone,
        )
    dm = cfg.get("display_metadata", {})
    if not isinstance(dm, dict):
        raise ValueError("Invalid display_metadata.")
    answer = render(
        engine,
        dict(
            event=event,
            edition=st["edition"],
            heading=dm.get("title"),
            message=dm.get("custom_message"),
            language=st.get("language", "classic"),
            font_style=st.get("font_style", "default"),
            options=st.get("options", {}),
        ),
    )
    if "items" not in answer:
        raise ValueError(f"Choose event.fold or utc_offset: {answer['offsets']}")
    w, h = design["size"]
    scale = min(w / 420, h / 594)
    for field, minimum in answer.get("min_scale", {}).items():
        if scale < minimum:
            raise ValueError(f"{field}在此尺寸下小于 8 pt，请缩短文字或选择更大尺寸。")
    notes = answer["reading"] if cfg.get("print", {}).get("reading_page") else None
    return encode(answer["items"], design, formats, notes)
