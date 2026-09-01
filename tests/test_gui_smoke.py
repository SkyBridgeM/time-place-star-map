from __future__ import annotations

import importlib
from pathlib import Path

import pytest


def test_gui_module_imports_without_starting_server() -> None:
    gui = importlib.import_module("time_place_star_map.gui")
    assert hasattr(gui, "create_app")
    assert hasattr(gui, "NICEGUI_AVAILABLE")


def test_form_snapshot_restores_open_new_fields_and_print_ratio() -> None:
    from time_place_star_map.gui import _form_values_from_config, _preview_dimensions

    config = {
        "event": {"date": "2031-07-08", "time": "06:07", "place": "Fixture", "display_place": "Fixture display"},
        "display_metadata": {
            "custom_message": "Line one\nLine two",
            "show_coordinates": True,
            "show_timezone": True,
            "show_cardinal_directions": True,
        },
        "visual": {
            "constellations": {"lines": False, "labels": False},
            "bright_star_labels": {"enabled": False},
            "planets": {"labels": False, "show_moon": False, "show_sun": True},
        },
        "print": {
            "paper_size": "custom",
            "width_mm": 500,
            "height_mm": 700,
            "bleed_mm": 3,
            "dpi": 600,
            "crop_marks": True,
        },
    }
    values = _form_values_from_config(config)
    assert values == {
        "date": "2031-07-08",
        "time": "06:07",
        "place": "Fixture display",
        "paper_size": "custom",
        "width_mm": "500",
        "height_mm": "700",
        "bleed_mm": "3",
        "dpi": "600",
        "crop_marks": True,
        "custom_message": "Line one\nLine two",
        "show_constellation_lines": False,
        "show_constellation_names": False,
        "show_star_names": False,
        "show_planet_labels": False,
        "show_moon": False,
        "show_sun": True,
        "show_coordinates": True,
        "show_timezone": True,
        "show_cardinals": True,
    }
    assert _preview_dimensions("a4") == (210.0, 297.0)
    assert _preview_dimensions("custom", "500", "700") == (500.0, 700.0)
    assert _preview_dimensions("custom", "", "") == (500.0, 700.0)


def test_dirty_state_blocks_stale_export_and_save_uses_current_snapshot(tmp_path: Path) -> None:
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import _GUIState, _config_from_form_values
    from time_place_star_map.models import RenderResult

    engine = StarMapEngine()
    base = engine.new_project()
    old_result = RenderResult(tmp_path, {"svg": tmp_path / "old.svg"})
    state = _GUIState(engine=engine, config=base, result=old_result)
    assert state.preview_is_current
    state.invalidate_preview()
    assert state.dirty is True
    assert state.result is None
    assert state.preview_is_current is False

    values = {
        "date": "2031-07-08",
        "time": "06:07",
        "place": "Current form place",
        "paper_size": "custom",
        "width_mm": "500",
        "height_mm": "700",
        "bleed_mm": "3",
        "dpi": "600",
        "crop_marks": True,
        "custom_message": "Current form message",
        "show_constellation_lines": False,
        "show_constellation_names": False,
        "show_star_names": False,
        "show_planet_labels": False,
        "show_moon": False,
        "show_sun": True,
        "show_coordinates": True,
        "show_timezone": True,
        "show_cardinals": True,
    }
    current = _config_from_form_values(base, values, output_directory=tmp_path)
    saved = engine.save_project(current, tmp_path / "current")
    loaded = engine.load_project(saved)
    assert loaded["event"]["date"] == "2031-07-08"
    assert loaded["event"]["place"] == "Current form place"
    assert loaded["display_metadata"]["custom_message"] == "Current form message"
    assert loaded["print"]["paper_size"] == "custom"
    assert loaded["print"]["width_mm"] == 500.0
    assert loaded["print"]["bleed_mm"] == 3.0
    assert loaded["visual"]["planets"]["show_sun"] is True


def test_place_invalidation_clears_confirmed_location_and_candidates() -> None:
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import _GUIState
    from time_place_star_map.models import LocationCandidate, ResolvedLocation

    state = _GUIState(
        engine=StarMapEngine(),
        location=ResolvedLocation("Old place", 1, 2, "Etc/GMT-2"),
        candidates=[LocationCandidate("Candidate", 1, 2)],
    )
    state.clear_location()
    assert state.location is None
    assert state.pending_candidate is None
    assert state.candidates == []


def test_gui_state_has_an_isolated_workspace_and_explicit_cleanup() -> None:
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import _GUIState

    first = _GUIState(engine=StarMapEngine())
    second = _GUIState(engine=StarMapEngine())
    try:
        assert first.render_directory != second.render_directory
        first_path = first.render_directory
        second_path = second.render_directory
        assert first_path.is_dir()
        assert second_path.is_dir()
        first.cleanup()
        assert not first_path.exists()
        assert second_path.is_dir()
        # Cleanup is safe when NiceGUI calls it more than once during teardown.
        first.cleanup()
    finally:
        second.cleanup()


def test_generate_validation_is_ordered_and_does_not_resolve_without_inputs() -> None:
    from time_place_star_map.gui import _missing_gui_inputs

    assert _missing_gui_inputs("", "", "", None) == [
        "Choose a date",
        "Choose a local time",
        "Enter and confirm a place",
    ]
    assert _missing_gui_inputs("2031-07-08", "06:07", "Greenwich", None) == [
        "Enter and confirm a place",
    ]


def test_preview_export_reuses_existing_artifact_and_reports_missing_file(tmp_path: Path) -> None:
    from time_place_star_map.gui import _preview_artifact
    from time_place_star_map.models import RenderResult

    pdf = tmp_path / "star-map-print.pdf"
    svg = tmp_path / "star-map.svg"
    png = tmp_path / "star-map-preview.png"
    for path in (pdf, svg, png):
        path.write_bytes(b"fixture")
    result = RenderResult(tmp_path, {"pdf": pdf, "svg": svg, "png": png})
    assert _preview_artifact(result, "pdf") == pdf
    assert _preview_artifact(result, ".svg") == svg
    assert _preview_artifact(result, "png") == png
    png.unlink()
    with pytest.raises(Exception, match="missing.*Generate"):
        _preview_artifact(result, "png")


def test_gui_canonical_config_does_not_persist_render_output(tmp_path: Path) -> None:
    from time_place_star_map.gui import _canonical_gui_config

    config = {"event": {"place": "Greenwich"}, "output": {"directory": str(tmp_path)}}
    canonical = _canonical_gui_config(config)
    assert "output" not in canonical
    assert config["output"]["directory"] == str(tmp_path)


@pytest.mark.skipif(
    not importlib.util.find_spec("nicegui"),
    reason="NiceGUI is an optional dependency for the core test environment",
)
def test_nicegui_application_construction() -> None:
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import create_app

    application = create_app(StarMapEngine())
    assert application is not None
