"""Regression tests for offline timezone lookup."""

import pytest

from time_place_star_map import artwork, astronomy
from time_place_star_map.engine import StarMapEngine


@pytest.mark.parametrize(
    ("lat", "lon", "expected"),
    [
        (31.2304, 121.4737, "Asia/Shanghai"),
        (-33.86, 151.21, "Australia/Sydney"),
        (35.6895, 139.6917, "Asia/Tokyo"),
        (40.7128, -74.006, "America/New_York"),
        (51.5072, -0.1276, "Europe/London"),
        (64.1466, -21.9426, "Atlantic/Reykjavik"),
        (43.8256, 87.6168, "Asia/Shanghai"),
    ],
)
def test_tzfpy_major_cities(lat, lon, expected):
    assert astronomy.timezone_at(lat, lon) == expected
    assert astronomy.resolve_timezone({}, lat, lon) == expected


def test_tzfpy_ocean_poles_and_bounds():
    # Open ocean & polar coordinates resolve to valid IANA zones.
    ocean = astronomy.timezone_at(0.0, -150.0)
    assert ocean and ocean.startswith("Etc/GMT")
    assert astronomy.timezone_at(90.0, 0.0) is not None
    assert astronomy.timezone_at(-90.0, 0.0) is not None

    # Out-of-range coordinates return None and raise RuntimeError when no explicit tz is set.
    assert astronomy.timezone_at(95.0, 0.0) is None
    assert astronomy.timezone_at(0.0, 190.0) is None
    with pytest.raises(RuntimeError, match="Could not resolve an IANA timezone"):
        astronomy.resolve_timezone({}, 95.0, 190.0)

    # Explicit timezone overrides coordinate lookup.
    assert astronomy.resolve_timezone({"timezone": "Asia/Shanghai"}, 95.0, 190.0) == "Asia/Shanghai"


def test_engine_timezone_cache_and_fallback():
    engine = StarMapEngine()
    assert engine._timezone_for_coordinates(-33.86, 151.21) == "Australia/Sydney"
    assert engine._timezone_for_coordinates(31.2304, 121.4737) == "Asia/Shanghai"
    assert engine._timezone_for_coordinates(999.0, 999.0) is None


def test_celestial_tile_deterministic():
    pole = (0.770102944, -0.626666909, 0.11931086)
    a = artwork._celestial_tile(pole, 128)
    b = artwork._celestial_tile(pole, 128)
    assert a.shape == (128, 128, 3)
    assert (a == b).all()
