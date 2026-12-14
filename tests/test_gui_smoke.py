from __future__ import annotations

import asyncio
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
        "time_precision": "exact",
        "date": "2031-07-08",
        "time": "06:07",
        "place": "Fixture",
        "display_place": "Fixture display",
        "title": "NIGHT SKY",
        "style_preset": "archive",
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
        "show_border": True,
        "show_coordinates": True,
        "show_timezone": True,
        "show_cardinals": True,
    }
    assert _preview_dimensions("a4") == (210.0, 297.0)
    assert _preview_dimensions("custom", "500", "700") == (500.0, 700.0)
    assert _preview_dimensions("custom", "", "") == (500.0, 700.0)


def test_style_defaults_follow_selected_preset_and_missing_title_uses_renderer_default() -> None:
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import _form_values_from_config

    engine = StarMapEngine()
    minimal = _form_values_from_config(
        {"style_preset": "minimal", "event": {"place": "Fixture"}},
        style_defaults=engine.style_preset_defaults("minimal"),
    )
    assert minimal["style_preset"] == "minimal"
    assert minimal["show_border"] is False
    assert minimal["show_constellation_names"] is False
    assert minimal["show_star_names"] is False
    assert minimal["show_planet_labels"] is False
    assert minimal["title"] == "NIGHT SKY"

    explicit_blank = _form_values_from_config(
        {
            "style_preset": "minimal",
            "event": {"place": "Fixture"},
            "display_metadata": {"title": None},
        },
        style_defaults=engine.style_preset_defaults("minimal"),
    )
    assert explicit_blank["title"] == ""


def test_style_switch_resets_visual_overrides_and_preserves_event_text_and_print() -> None:
    from time_place_star_map.engine import StarMapEngine

    engine = StarMapEngine()
    base = {
        "style_preset": "framed",
        "event": {
            "date": "2031-07-08",
            "time": "06:07",
            "place": "Confirmed place",
            "display_place": "Print label",
            "latitude": 51.4769,
            "longitude": -0.0005,
            "timezone": "Europe/London",
        },
        "display_metadata": {"title": "A title", "custom_message": "A message"},
        "print": {"paper_size": "a4", "bleed_mm": 3},
        "visual": {"stars": {"magnitude_limit": 99}, "constellations": {"lines": True}},
    }
    minimal = engine.apply_style_preset(base, "minimal")
    assert minimal["style_preset"] == "minimal"
    assert minimal["event"] == base["event"]
    assert minimal["display_metadata"] == base["display_metadata"]
    assert minimal["print"] == base["print"]
    assert minimal["visual"] == engine.style_preset_defaults("minimal")

    framed = engine.apply_style_preset(minimal, "framed")
    assert framed["style_preset"] == "framed"
    assert framed["visual"] == engine.style_preset_defaults("framed")
    assert framed["visual"] != base["visual"]


def test_custom_display_place_and_title_keep_confirmed_coordinates() -> None:
    from time_place_star_map.gui import _config_from_form_values
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.models import ResolvedLocation

    base = StarMapEngine().new_project()
    location = ResolvedLocation("Confirmed place", 51.4769, -0.0005, "Europe/London")
    values = {
        "date": "2031-07-08",
        "time": "06:07",
        "place": "Confirmed place",
        "display_place": "A private label",
        "title": "A title",
        "custom_message": "A message",
        "style_preset": "framed",
        "show_border": True,
        "show_constellation_lines": True,
        "show_constellation_names": True,
        "show_star_names": True,
        "show_planet_labels": True,
        "show_moon": True,
        "show_sun": False,
        "show_coordinates": False,
        "show_timezone": False,
        "show_cardinals": False,
        "paper_size": "a4",
        "bleed_mm": "0",
        "dpi": "300",
        "crop_marks": False,
    }
    config = _config_from_form_values(base, values, location)
    event = config["event"]
    assert event["place"] == "Confirmed place"
    assert event["display_place"] == "A private label"
    assert event["latitude"] == pytest.approx(51.4769)
    assert event["longitude"] == pytest.approx(-0.0005)
    assert event["timezone"] == "Europe/London"
    assert config["display_metadata"]["title"] == "A title"

    values.pop("title")
    preserved = _config_from_form_values(config, values, location)
    assert preserved["display_metadata"]["title"] == "A title"
    values["title"] = ""
    removed = _config_from_form_values(config, values, location)
    assert removed["display_metadata"]["title"] is None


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


def test_stale_preview_completion_cannot_commit_after_input_revision_changes(tmp_path: Path) -> None:
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import _GUIState
    from time_place_star_map.models import RenderResult

    async def scenario() -> None:
        old_result = RenderResult(tmp_path / "old", {})
        state = _GUIState(
            engine=StarMapEngine(),
            config={"event": {"date": "old"}},
            result=old_result,
        )
        request = state.begin_preview()
        assert request is not None
        token, revision = request
        gate = asyncio.Event()
        new_result = RenderResult(tmp_path / "new", {})

        async def finish_old_request() -> bool:
            await gate.wait()
            committed = state.commit_preview(
                token,
                revision,
                {"event": {"date": "old"}},
                new_result,
            )
            state.finish_preview(token)
            return committed

        task = asyncio.create_task(finish_old_request())
        await asyncio.sleep(0)
        state.invalidate_preview()
        gate.set()

        assert await task is False
        assert state.config == {"event": {"date": "old"}}
        assert state.result is None
        assert state.dirty is True
        assert state.preview_in_flight is False

    asyncio.run(scenario())


def test_preview_requests_are_serialized_and_new_completion_wins(tmp_path: Path) -> None:
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import _GUIState
    from time_place_star_map.models import RenderResult

    state = _GUIState(engine=StarMapEngine())
    first = state.begin_preview()
    assert first is not None
    assert state.begin_preview() is None
    state.invalidate_preview()
    first_token, _ = first
    assert state.finish_preview(first_token) is True

    second = state.begin_preview()
    assert second is not None
    second_token, second_revision = second
    result = RenderResult(tmp_path / "current", {})
    assert state.commit_preview(second_token, second_revision, {"event": {"date": "current"}}, result)
    assert state.preview_is_current
    assert state.finish_preview(second_token) is True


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


@pytest.mark.parametrize("fold,expected_hour", [(0, 0), (1, 1)])
def test_approximate_repeated_time_roundtrip(tmp_path, fold, expected_hour):
    from scripts.render_star_map import resolve_event
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import _config_from_form_values, _form_values_from_config

    engine = StarMapEngine()
    config = engine.new_project()
    config["event"].update(date="2024-10-27", time="01:30", time_precision="approximate")
    location = engine.resolve_location(config["event"], display_name=config["event"]["place"])
    values = _form_values_from_config(config)
    values["fold"] = fold
    form = _config_from_form_values(config, values, location)
    reopened = engine.load_project(engine.save_project(form, tmp_path / "clock.starmap"))
    event = resolve_event(reopened)
    assert event.utc_dt.hour == expected_hour
    assert event.fold == fold
    assert event.time_precision == "approximate"
    assert _form_values_from_config(reopened)["time_precision"] == "approximate"

    reopened["event"]["utc_offset"] = event.utc_offset
    values.update(date="2024-10-28", fold=None)
    changed = _config_from_form_values(reopened, values, location)
    assert "fold" not in changed["event"]
    assert "utc_offset" not in changed["event"]


def test_repeated_time_options_only_for_valid_overlap():
    from time_place_star_map.engine import StarMapEngine

    offsets = StarMapEngine.repeated_time_offsets
    assert offsets("2024-10-27", "01:30", "Europe/London") == {0: "+01:00", 1: "+00:00"}
    assert offsets("2024-10-27", "01:30", "Asia/Shanghai") == {}
    assert offsets("2024-03-31", "01:30", "Europe/London") == {}
    assert offsets("", "01:30", "Europe/London") == {}


def test_preview_does_not_save_changes():
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import _GUIState

    state = _GUIState(engine=StarMapEngine(), unsaved=True)
    try:
        token, revision = state.begin_preview()
        assert state.commit_preview(token, revision, {}, object())
        assert state.unsaved and not state.dirty
    finally:
        state.cleanup()
