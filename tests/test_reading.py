"""Geometric sky, independent ephemeris checks and optional print notes."""

from io import BytesIO

import numpy as np
import pytest
from pypdf import PdfReader

from time_place_star_map import artwork, astronomy, reading
from time_place_star_map.export import generate
from time_place_star_map.render import EDITIONS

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
    reason="Requires cached DE440s, Hipparcos and Stellarium",
)


def event(date="01-18", time="12:00", lat=31.23, lon=121.47):
    return {
        "date": "2024-" + date,
        "time": time,
        "latitude": lat,
        "longitude": lon,
        "place": "Site",
        "timezone": "UTC",
    }


def resolve(*args):
    return astronomy.resolve_event({"event": event(*args)})


def test_thresholds_and_phase_bins():
    assert [
        reading.sunlight(a) for a in (0, -0.001, -6, -6.001, -12, -12.001, -18, -18.001)
    ] == [
        "白昼",
        "民用晨昏",
        "民用晨昏",
        "航海晨昏",
        "航海晨昏",
        "天文晨昏",
        "天文晨昏",
        "夜间",
    ]
    assert tuple(reading.phase_name(i) for i in range(0, 360, 45)) == reading.PHASES
    assert reading.phase_name(359.99) == "新月"


@pytest.mark.parametrize("fraction", [0, 0.05, 0.5, 0.78, 1])
def test_lunar_disk_area(fraction):
    x, y = reading.lunar_shape(fraction, -73).T
    assert abs(x @ np.roll(y, 1) - y @ np.roll(x, 1)) / (2 * np.pi) == pytest.approx(
        fraction, abs=0.0002
    )


@data
@pytest.mark.parametrize(
    "date,time,angle",
    [
        ("01-04", "03:30", 270),
        ("01-11", "11:57", 0),
        ("01-18", "03:53", 90),
        ("01-25", "17:54", 180),
    ],
)
def test_astropixels_phase_times(date, time, angle):
    sky = artwork.sky_for(resolve(date, time))[2]
    assert abs((sky["phase"] - angle + 180) % 360 - 180) < 0.01
    assert sky["moon"] == reading.PHASES[angle // 45]


@data
@pytest.mark.parametrize(
    "args,moon,sun,pct",
    [
        ((), (57.135738, 242.856722), (-34.701448, 265.393468), 53.43135),
        (
            ("01-03", "21:00", -33.87, 151.21),
            (53.645392, 325.035013),
            (24.546471, 101.926005),
            53.08856,
        ),
    ],
)
def test_horizons_airless_and_limb(args, moon, sun, pct):
    # JPL Horizons DE441, geodetic zero height. Independently step along
    # the great circle using 3D vectors, then project both endpoints.
    sky = artwork.sky_for(resolve(*args))[2]
    assert sky["positions"]["Moon"] == pytest.approx(moon, abs=0.001)
    assert sky["positions"]["Sun"] == pytest.approx(sun, abs=0.001)
    assert sky["fraction"] * 100 == pytest.approx(pct, abs=0.01)

    def vector(pair):
        h, a = np.radians(pair)
        return np.array([np.cos(h) * np.cos(a), np.cos(h) * np.sin(a), np.sin(h)])

    def point(v):
        h, a = np.degrees([np.arcsin(v[2] / np.linalg.norm(v)), np.arctan2(v[1], v[0])])
        x, y, _ = astronomy.sky_project(h, a)
        return np.array([x, -y])

    m, s = vector(moon), vector(sun)
    step = point(m + 1e-6 * s) - point(m)
    assert sky["angle"] == pytest.approx(np.degrees(np.arctan2(*step[::-1])), abs=0.005)
    lit = reading.lunar_shape(sky["fraction"], sky["angle"])
    assert lit[48] @ step > 0


@data
@pytest.mark.parametrize("edition", EDITIONS)
def test_legend_and_switches(edition):
    a = artwork.build(resolve(), edition, "", "", {})
    assert "Moon" in a["bodies"]
    assert any(i[0] == "path" and i[-1] == 12 for i in a["items"])
    legend = "".join(row["label"] for row in a["reading"]["legend"])
    assert ("黄道" in legend) == (edition == "archive")
    assert ("折线" in legend) == (edition != "celestial")
    b = artwork.build(
        resolve(),
        edition,
        "",
        "",
        {"moon": False, "lines": False, "labels": False, "engravings": False},
    )
    assert "Moon" not in b["bodies"]
    assert a["reading"]["groups"] == b["reading"]["groups"]
    assert not any(i[0] == "path" and i[-1] == 12 for i in b["items"])
    assert all(
        word not in str(b["reading"]["legend"])
        for word in ["月盘", "折线", "标注", "版画"]
    )


@data
def test_below_horizon_and_twilight(monkeypatch):
    a = artwork.build(resolve("01-11", "11:57"), "museum", "", "", {})
    assert (
        "Moon" not in a["bodies"] and "地平线下" in a["reading"]["groups"][0][1][1][0]
    )
    labels = []
    original = artwork.tracked_widths

    def capture(text, font, size):
        labels.append(text)
        return original(text, font, size)

    monkeypatch.setattr(artwork, "tracked_widths", capture)
    b = artwork.build(
        resolve("12-21", "11:00", 78, 15), "editorial", "", "", {"sun": True}
    )
    assert b["reading"]["state"] == "航海晨昏 · 极夜"
    assert "TWILIGHT" in labels and "Sun" not in b["bodies"]
    for lat, polar in [(78, "极昼"), (-78, "极夜")]:
        assert artwork.sky_for(resolve("06-21", "00:00", lat, 15))[2]["polar"] == polar


@data
@pytest.mark.parametrize("bleed", [0, 3])
def test_optional_page(bleed):
    cfg = {
        "event": event(),
        "studio": {"edition": "archive"},
        "print": {
            "paper_size": "custom",
            "width_mm": 180,
            "height_mm": 300,
            "bleed_mm": bleed,
        },
    }

    def pages():
        return PdfReader(BytesIO(generate(cfg, ("pdf",))["pdf"])).pages

    first = pages()
    cfg["print"]["reading_page"] = True
    both = pages()
    assert (len(first), len(both)) == (1, 2)
    assert first[0].get_contents().get_data() == both[0].get_contents().get_data()
    for key in ("mediabox", "trimbox", "bleedbox"):
        assert getattr(first[0], key) == getattr(both[1], key)
