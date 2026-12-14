from __future__ import annotations

from pathlib import Path

import pytest

from time_place_star_map.engine import StarMapEngine
from time_place_star_map.errors import AmbiguousLocationError, ExportError
from time_place_star_map.models import LocationCandidate


def test_manual_resolution_skips_geocoder_and_apply_location() -> None:
    engine = StarMapEngine()
    resolved = engine.resolve_location(
        latitude=51.4769,
        longitude=-0.0005,
        timezone="Europe/London",
        display_name="Greenwich, London",
    )
    config = engine.apply_location({"event": {"date": "2026-01-01", "time": "22:00"}}, resolved)
    assert config["event"]["latitude"] == pytest.approx(51.4769)
    assert config["event"]["longitude"] == pytest.approx(-0.0005)
    assert config["event"]["timezone"] == "Europe/London"
    assert config["event"]["display_place"] == "Greenwich, London"


def test_search_returns_multiple_candidates_and_resolution_does_not_pick_first(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeResult:
        def __init__(self, address: str, lat: float, lon: float, place_id: int) -> None:
            self.address = address
            self.latitude = lat
            self.longitude = lon
            self.raw = {"address": {"city": address}, "place_id": place_id}

    class FakeGeocoder:
        def __init__(self, **_: object) -> None:
            pass

        def geocode(self, *_: object, **__: object) -> list[FakeResult]:
            return [
                FakeResult("Cambridge, England, United Kingdom", 52.2053, 0.1218, 1),
                FakeResult("Cambridge, Massachusetts, United States", 42.3736, -71.1097, 2),
            ]

    monkeypatch.setattr("geopy.geocoders.Nominatim", FakeGeocoder)
    engine = StarMapEngine()
    candidates = engine.search_locations("Cambridge")
    assert len(candidates) == 2
    assert all(isinstance(item, LocationCandidate) for item in candidates)
    with pytest.raises(AmbiguousLocationError) as error:
        engine.resolve_location("Cambridge")
    assert len(error.value.candidates) == 2
    selected = engine.resolve_location(candidates[1])
    assert selected.latitude == pytest.approx(42.3736)


def test_location_search_is_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"count": 0}

    class FakeResult:
        address = "Greenwich, London, United Kingdom"
        latitude = 51.4769
        longitude = -0.0005
        raw = {"place_id": 1, "address": {}}

    class FakeGeocoder:
        def __init__(self, **_: object) -> None:
            pass

        def geocode(self, *_: object, **__: object) -> list[FakeResult]:
            calls["count"] += 1
            return [FakeResult()]

    monkeypatch.setattr("geopy.geocoders.Nominatim", FakeGeocoder)
    engine = StarMapEngine()
    first = engine.search_locations(" Greenwich ")
    second = engine.search_locations("greenwich")
    assert first == second
    assert calls["count"] == 1


def test_project_roundtrip_and_extension(tmp_path: Path) -> None:
    engine = StarMapEngine()
    config = {"event": {"date": "2026-01-01", "time": "22:00", "place": "Test"}}
    path = engine.save_project(config, tmp_path / "archive")
    assert path.name == "archive.starmap"
    text = path.read_text(encoding="utf-8")
    assert "format: time-place-star-map" in text
    loaded = engine.load_project(path)
    assert loaded["event"] == config["event"]
    assert loaded["style_preset"] == "framed"


def test_export_rejects_unknown_format_without_rendering() -> None:
    engine = StarMapEngine()
    with pytest.raises(ExportError, match="Unsupported export"):
        engine.export({}, formats=["webp"])


def test_render_lock_is_shared_per_engine() -> None:
    engine = StarMapEngine()
    assert engine.render_lock is engine.render_lock
