"""Print and projection checks for Studio 1.7."""

import math
from io import BytesIO
from itertools import combinations, product

import pytest
from pypdf import PdfReader

from time_place_star_map import artwork, astronomy
from time_place_star_map.engine import StarMapEngine
from time_place_star_map.export import generate
from time_place_star_map.language import NAMES, date_label, direction
from time_place_star_map.render import EDITIONS, project_config, render

CACHE = astronomy.cache_dir_from_config({})
data = pytest.mark.skipif(
    not all(
        (CACHE / name).exists()
        for name in (
            "skyfield/de440s.bsp",
            "skyfield/hip_main.dat",
            f"stellarium/western-{astronomy.STELLARIUM_COMMIT}.json",
        )
    ),
    reason="Needs cached astronomy data",
)


def site(south=True, month=7):
    return {
        "place": "Sydney" if south else "Shanghai",
        "date": f"2024-{month:02}-18",
        "time": "21:00",
        "latitude": -33.86 if south else 31.23,
        "longitude": 151.21 if south else 121.47,
        "timezone": "Australia/Sydney" if south else "Asia/Shanghai",
    }


def test_language_schema():
    assert set(astronomy.BRIGHT_STAR_NAMES.values()) <= NAMES.keys()
    assert direction("both", "SW") == "西南 SW"
    assert direction("zh", "E") == "东"
    dt = astronomy.resolve_event({"event": site()}).local_dt
    assert date_label(dt, "both", "", True) == "2024年7月18日 · 18 July 2024"
    cfg = {"event": site(), "studio": {"edition": "museum", "language": "unsupported"}}
    with pytest.raises(ValueError, match="语言"):
        project_config(cfg)
    with pytest.raises(ValueError, match="语言"):
        render(StarMapEngine(), {"event": site(), **cfg["studio"]}, words_only=True)


@data
@pytest.mark.parametrize("edition", EDITIONS)
def test_bilingual_words_and_notes(edition):
    engine = StarMapEngine()
    req = {
        "event": site(),
        "edition": edition,
        "heading": "夜 · iLove",
        "message": "Just us · 同行",
        "language": "both",
    }
    words = render(engine, req, words_only=True)
    full = render(engine, req)
    assert words["items"] == full["items"][-full["word_count"] :]
    assert words["min_scale"] == full["min_scale"]
    assert "盈凸月 · Waxing gibbous" in str(full["reading"])
    for lang in ["en", "zh"]:
        other = render(engine, req | {"language": lang}, words_only=True)
        assert other == words
    assert full["sky"]["fraction"] > 0.8


@data
@pytest.mark.parametrize(
    ("south", "month"), list(product([True, False], [1, 4, 7, 10]))
)
def test_seasonal_plates(south, month):
    ev = astronomy.resolve_event({"event": site(south, month)})
    centres = artwork.sky_for(ev)[4]
    result = artwork.build(ev, "museum", "", "", {"language": "both", "expanded": True})
    plates = result["plates"]
    assert plates and len(plates) == sum(i[0] == "img" for i in result["items"])
    keys = {p["key"] for p in plates}
    assert keys <= centres.keys()
    if south:
        assert keys & {"Phe", "Dor", "Pav", "Car"}
    for p in plates:
        assert "座 · " in p["caption"]
        a, b, c, d = p["rect"]
        assert all(
            math.hypot(x - 210, y - 245) <= 170.001 for x, y in product((a, b), (c, d))
        )
    for p, q in combinations(plates, 2):
        a, b, c, d = p["rect"]
        l, r, t, h = q["rect"]
        assert b + 2 <= l or r + 2 <= a or d + 2 <= t or h + 2 <= c


@data
def test_switches_and_legacy():
    ev = astronomy.resolve_event({"event": site(False, 1)})

    def plates(**options):
        return artwork.build(ev, "museum", "", "", options)["plates"]

    assert plates() == plates(expanded=False, language="classic")
    assert all(p["key"] in {"UMa", "Cyg", "Ori", "Peg"} for p in plates())
    assert all(
        p["caption"].endswith("座") for p in plates(language="zh", expanded=False)
    )
    muted = plates(expanded=True, labels=False)
    assert muted and not any(p["caption"] for p in muted)
    assert not plates(expanded=True, engravings=False)


@data
def test_frame_is_preview_only():
    st = {"edition": "museum", "language": "both"}
    cfg = {
        "event": site(),
        "studio": st,
        "print": {
            "paper_size": "custom",
            "width_mm": 180,
            "height_mm": 300,
            "bleed_mm": 3,
        },
    }
    single = generate(cfg, ("png", "pdf"))
    st["frame"] = {"enabled": True, "mat_mm": 100, "finish": "oak", "wall": "dark"}
    cfg["print"]["reading_page"] = True
    double = generate(cfg, ("png", "pdf"))
    assert single["png"] == double["png"]
    a, b = (PdfReader(BytesIO(d["pdf"])).pages for d in (single, double))
    assert len(a) == 1 and len(b) == 2
    assert a[0].get_contents().get_data() == b[0].get_contents().get_data()
    assert a[0].trimbox == b[1].trimbox


@data
@pytest.mark.parametrize(("edition", "limit"), [("archive", 92), ("editorial", 94)])
def test_december_date_column(monkeypatch, edition, limit):
    original = artwork.positioned_text
    widths = []

    def capture(x, s, sz, font, align, track):
        if "DEC" in s and "年" in s:
            widths.append(artwork.text_bounds(s, font).width * sz)
        yield from original(x, s, sz, font, align, track)

    monkeypatch.setattr(artwork, "positioned_text", capture)
    ev = astronomy.resolve_event({"event": site(True, 12)})
    artwork.build(ev, edition, "星" * 30, "", {"language": "both"})
    assert len(widths) == 1 and widths[0] <= limit + 1e-6
