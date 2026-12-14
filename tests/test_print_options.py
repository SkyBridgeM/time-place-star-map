import pytest

from scripts import render_star_map as renderer
from time_place_star_map.engine import StarMapEngine
from time_place_star_map.print_options import PALETTES, PAPER_LABELS, apply_inks, visual_inks


@pytest.mark.parametrize("paper", [p for p in PAPER_LABELS if p != "custom"])
def test_frame_matches_trim_and_bleed(paper):
    dims = renderer.resolve_print_dimensions({"paper_size": paper, "bleed_mm": 3})
    width, height = renderer.PAPER_MM[paper.upper()]
    assert (width, height) == (dims.trim_width_mm, dims.trim_height_mm)
    assert (width + 6, height + 6) == (dims.document_width_mm, dims.document_height_mm)


@pytest.mark.parametrize("colors", PALETTES.values())
def test_ink_project_roundtrip(tmp_path, colors):
    engine = StarMapEngine()
    base = engine.new_project()
    base["print"] = {"paper_size": "30x40"}
    apply_inks(base.setdefault("visual", {}), colors)
    path = engine.save_project(base, tmp_path / "palette.starmap")
    resolved = engine.resolve_config(engine.load_project(path))
    assert visual_inks(resolved["visual"]) == colors
    assert resolved["print"]["width_mm"] == 300
    assert resolved["print"]["height_mm"] == 400


def test_invalid_color():
    with pytest.raises(ValueError, match="颜色"):
        apply_inks({}, ["#12345G"] * 4)
