from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import render_star_map as renderer


def _event() -> dict[str, object]:
    return {
        "date": "2026-01-01",
        "time": "22:00",
        "place": "Fixture",
        "latitude": 51.4769,
        "longitude": -0.0005,
        "timezone": "Europe/London",
    }


def test_approved_framed_and_minimal_visual_values() -> None:
    framed = renderer.resolve_style_preset("framed")
    assert framed["border"] == {"enabled": True, "inset_mm": 18, "width_mm": 0.18}
    assert framed["stars"] == {
        "magnitude_limit": 6.5,
        "min_size_pt2": 0.22,
        "max_size_pt2": 31.0,
        "faint_alpha": 0.38,
        "bright_alpha": 0.98,
    }
    assert framed["constellations"] == {
        "lines": True,
        "line_width_mm": 0.13,
        "line_alpha": 0.30,
        "labels": "sparse",
        "max_labels": 6,
    }
    assert framed["bright_star_labels"] == {"enabled": True, "max_labels": 4}
    assert framed["planets"] == {"labels": True, "show_moon": True, "show_sun": False}
    assert framed["typography"]["title_pt_a2"] == 21
    assert framed["typography"]["title_min_pt"] == 18
    assert framed["typography"]["title_max_pt"] == 28
    assert framed["typography"]["title_color"] == "#D7D7D2"
    assert framed["typography"]["title_alpha"] == 1.0
    assert framed["typography"]["title_weight"] == "normal"
    assert framed["layout"]["section_gap_mm"] == 5

    minimal = renderer.resolve_style_preset("minimal")
    assert minimal["border"]["enabled"] is False
    assert minimal["constellations"] == {
        "lines": True,
        "line_width_mm": 0.10,
        "line_alpha": 0.17,
        "labels": False,
        "max_labels": 6,
    }
    assert minimal["bright_star_labels"] == {"enabled": False, "max_labels": 4}
    assert minimal["planets"] == {"labels": False, "show_moon": True, "show_sun": False}
    assert minimal["typography"]["title_pt_a2"] == 30
    assert minimal["layout"]["section_gap_mm"] == 7


def test_archive_preset_is_current_museum_visual_baseline() -> None:
    archive = renderer.resolve_style_preset("archive")
    source = renderer.load_yaml(renderer.STYLE_PATH)
    for key in ("name", "background", "foreground", "secondary", "faint", "border", "sky",
                "responsive", "stars", "constellations", "bright_star_labels", "planets",
                "typography", "layout"):
        assert archive[key] == source[key]


def test_missing_preset_is_framed_and_legacy_poster_is_archive() -> None:
    fresh = renderer.resolve_config({"event": _event()})
    assert fresh["style_preset"] == "framed"
    assert fresh["visual"] == renderer.resolve_style_preset("framed")

    legacy = renderer.resolve_config({"event": _event(), "poster": {"paper_size": "A4"}})
    assert legacy["style_preset"] == "archive"
    assert legacy["visual"] == renderer.resolve_style_preset("archive")
    assert legacy["print"]["paper_size"] == "A4"


def test_explicit_visual_override_is_layered_after_preset() -> None:
    resolved = renderer.resolve_config(
        {
            "event": _event(),
            "style_preset": "minimal",
            "visual": {"planets": {"show_moon": False}, "stars": {"magnitude_limit": 5.0}},
        }
    )
    assert resolved["style_preset"] == "minimal"
    assert resolved["visual"]["planets"]["show_moon"] is False
    assert resolved["visual"]["constellations"]["labels"] is False
    assert resolved["astronomy"]["magnitude_limit"] == 5.0


def test_preset_roundtrip_keeps_selected_visual_layer() -> None:
    resolved = renderer.resolve_config(
        {
            "event": _event(),
            "style_preset": "framed",
            "visual": {"constellations": {"max_labels": 3}},
        }
    )
    replayed = renderer.resolve_config(resolved)
    assert replayed["style_preset"] == "framed"
    assert replayed["visual"] == resolved["visual"]
    assert replayed["event"] == resolved["event"]
    assert replayed["print"] == resolved["print"]


def test_apply_style_preset_resets_visuals_preserves_request_and_magnitude() -> None:
    config = {
        "event": _event(),
        "display_metadata": {"title": "A title", "custom_message": "Keep this"},
        "astronomy": {"magnitude_limit": 5.5},
        "print": {"paper_size": "A4"},
        "visual": {"border": {"enabled": True}, "stars": {"magnitude_limit": 4.0}},
        "poster": {
            "constellation_lines": False,
            "magnitude_limit": 4.0,
            "title": "A title",
            "paper_size": "A4",
        },
    }
    switched = renderer.apply_style_preset(config, "minimal")
    assert switched["style_preset"] == "minimal"
    assert switched["visual"] == renderer.resolve_style_preset("minimal")
    assert switched["astronomy"]["magnitude_limit"] == 5.5
    assert switched["display_metadata"] == config["display_metadata"]
    assert switched["print"] == config["print"]
    assert switched["poster"] == {"title": "A title", "paper_size": "A4"}
    assert config["visual"]["border"]["enabled"] is True
    assert config["poster"]["constellation_lines"] is False


def test_apply_style_preset_migrates_legacy_magnitude_choice() -> None:
    switched = renderer.apply_style_preset(
        {"event": _event(), "poster": {"magnitude_limit": 5.25}},
        "framed",
    )
    assert switched["astronomy"]["magnitude_limit"] == 5.25
    assert "magnitude_limit" not in switched["poster"]


def test_style_preset_validation() -> None:
    with pytest.raises(ValueError, match="style_preset"):
        renderer.resolve_style_preset("unknown")
    with pytest.raises(ValueError, match="style_preset"):
        renderer.resolve_config({"event": _event(), "style_preset": "unknown"})
