from __future__ import annotations

import pytest

from time_place_star_map.engine import StarMapEngine
from time_place_star_map.errors import AmbiguousLocationError
from time_place_star_map.models import LocationCandidate


def test_manual_resolution_skips_geocoder_and_apply_location() -> None:
    engine = StarMapEngine()
    resolved = engine.resolve_location(
        latitude=51.4769,
        longitude=-0.0005,
        timezone="Europe/London",
        display_name="Greenwich, London",
    )
    config = engine.apply_location(
        {"event": {"date": "2026-01-01", "time": "22:00"}}, resolved
    )
    assert config["event"]["latitude"] == pytest.approx(51.4769)
    assert config["event"]["longitude"] == pytest.approx(-0.0005)
    assert config["event"]["timezone"] == "Europe/London"
    assert config["event"]["display_place"] == "Greenwich, London"


def test_search_returns_multiple_candidates_and_resolution_does_not_pick_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
                FakeResult(
                    "Cambridge, Massachusetts, United States", 42.3736, -71.1097, 2
                ),
            ]

    monkeypatch.setattr("geopy.geocoders.Nominatim", FakeGeocoder)
    engine = StarMapEngine()
    candidates = engine.search_locations("Cambridge", mode="online")
    assert len(candidates) == 2
    assert all(isinstance(item, LocationCandidate) for item in candidates)
    with pytest.raises(AmbiguousLocationError) as error:
        engine.resolve_location("Cambridge", mode="online")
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
    first = engine.search_locations(" Greenwich ", mode="online")
    second = engine.search_locations("greenwich", mode="online")
    assert first == second
    assert calls["count"] == 1
