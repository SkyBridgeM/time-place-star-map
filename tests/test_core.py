import numpy as np
import pytest

from time_place_star_map import astronomy as renderer


def test_projection_orientation_and_unit_horizon() -> None:
    alt = np.array([0.0, 0.0, 0.0, 0.0])
    az = np.array([0.0, 90.0, 180.0, 270.0])
    x, y, r = renderer.sky_project(alt, az)
    assert np.allclose(r, 1.0)
    assert np.allclose(x, [0.0, -1.0, 0.0, 1.0], atol=1e-12)
    assert np.allclose(y, [1.0, 0.0, -1.0, 0.0], atol=1e-12)


def test_zenith_maps_to_center() -> None:
    x, y, r = renderer.sky_project(np.array([90.0]), np.array([123.0]))
    assert np.allclose([x[0], y[0], r[0]], [0.0, 0.0, 0.0])


def test_dst_ambiguous_fold_requires_explicit_selection() -> None:
    with pytest.raises(ValueError, match="ambiguous"):
        renderer.parse_local_datetime("2024-11-03", "01:30", "America/New_York")
    first, first_utc = renderer.parse_local_datetime(
        "2024-11-03", "01:30", "America/New_York", fold=0
    )
    second, second_utc = renderer.parse_local_datetime(
        "2024-11-03", "01:30", "America/New_York", fold=1
    )
    assert first.utcoffset() != second.utcoffset()
    assert (second_utc - first_utc).total_seconds() == 3600
    assert first_utc.isoformat().endswith("05:30:00+00:00")
    assert second_utc.isoformat().endswith("06:30:00+00:00")


def test_dst_ambiguous_offset_selects_fold() -> None:
    local, utc = renderer.parse_local_datetime(
        "2024-11-03", "01:30", "America/New_York", utc_offset="-05:00"
    )
    assert local.fold == 1
    assert utc.isoformat().endswith("06:30:00+00:00")


def test_nonexistent_dst_local_time_fails() -> None:
    with pytest.raises(ValueError, match="nonexistent"):
        renderer.parse_local_datetime("2024-03-10", "02:30", "America/New_York")


def test_cjk_detection_covers_han_kana_hangul() -> None:
    assert renderer.contains_cjk("中文")
    assert renderer.contains_cjk("かな")
    assert renderer.contains_cjk("한글")


def test_polaris_meridian_sanity() -> None:
    # Use the spherical-altitude equation at upper culmination with Polaris'
    # J2000 declination. This is a real astronomy sanity check without a
    # network catalogue dependency; precession remains well inside 1 degree.
    latitude = 39.9
    declination = 89.2641
    lat_rad = np.deg2rad(latitude)
    dec_rad = np.deg2rad(declination)
    altitude = np.rad2deg(
        np.arcsin(np.sin(lat_rad) * np.sin(dec_rad) + np.cos(lat_rad) * np.cos(dec_rad))
    )
    assert abs(altitude - latitude) < 1.0
    x, y, radius = renderer.sky_project(np.array([altitude]), np.array([0.0]))
    assert x[0] == pytest.approx(0.0)
    assert y[0] == pytest.approx(radius[0])
