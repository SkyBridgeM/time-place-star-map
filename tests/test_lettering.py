"""Print bounds and daylight regressions for all Studio output formats."""

import pytest

from time_place_star_map import artwork, astronomy
from time_place_star_map.engine import StarMapEngine
from time_place_star_map.render import render

PLACE = "中华人民共和国上海市浦东新区陆家嘴街道世纪大道一号东方明珠广播电视塔城市观光厅一层露天观景平台"
MESSAGE = (
    "从上海出发，愿你走过的每一座城市都有星光，愿你无论身在何方，回头都能望见我们共同的那片天空。"
    * 3
)


@pytest.mark.parametrize(
    "width,preferred", [(380, 11.2), (284, 11.6), (380, 10.7), (380, 10.5)]
)
def test_wrap_full_message_at_a4(width, preferred):
    lines, size, _ = artwork.fit_lettering(MESSAGE, "c", preferred, width, rows=3)
    assert "".join(lines) == MESSAGE
    assert 1 < len(lines) <= 3
    assert size * artwork.u / 2 >= 8
    for line in lines:
        assert artwork.text_bounds(line, "c").width * size <= width + 1e-6
    assert artwork.fit_lettering("For you", "c", preferred, width, rows=3) == (
        ["For you"],
        preferred,
        0,
    )


def test_museum_place_reserves_time_column():
    for text in (PLACE, "上海", "东方明珠" * 9):
        lines, size, gap = artwork.fit_lettering(text, "c", 6.8, 280, track=2)
        assert lines == [text]
        assert size * artwork.u / 2 >= 8
        if gap:
            width = sum(artwork.text_bounds(ch, "c").width * size for ch in text)
            width += (len(text) - 1) * gap
        else:
            width = artwork.text_bounds(text, "c").width * size
        assert width <= 280 + 1e-6
        if text == "上海":
            assert (size, gap) == (6.8, 2)


@pytest.mark.parametrize("hour,day", [("12:00", True), ("20:00", False)])
@pytest.mark.parametrize("sun", [True, False])
def test_editorial_solar_horizon(monkeypatch, hour, day, sun):
    cache = astronomy.cache_dir_from_config({})
    if not all(
        (cache / path).exists()
        for path in (
            "skyfield/de440s.bsp",
            "skyfield/hip_main.dat",
            f"stellarium/western-{astronomy.STELLARIUM_COMMIT}.json",
        )
    ):
        pytest.skip("Requires cached sky data")
    labels = []
    original = artwork.tracked_widths

    def capture(text, font, size):
        labels.append(text)
        return original(text, font, size)

    monkeypatch.setattr(artwork, "tracked_widths", capture)
    event = {
        "place": "Shanghai",
        "latitude": 31.23,
        "longitude": 121.47,
        "date": "2024-01-01",
        "time": hour,
        "timezone": "Asia/Shanghai",
    }
    result = render(
        StarMapEngine(),
        {"event": event, "edition": "editorial", "options": {"sun": sun}},
    )
    assert result["daylight"] is day
    assert ("Sun" in result["bodies"]) == (day and sun)
    assert ("DAY SKY" if day else "NIGHT SKY") in labels


def test_manual_lines_never_rebalance(monkeypatch):
    monkeypatch.setattr(artwork, "balanced_lines", lambda *args: pytest.fail("rewrapped"))
    text = "Wide" * 10 + "\nA\n"
    lines, size, gap = artwork.fit_lettering(text, "c", 11, 120, rows=3)
    assert lines == ["Wide" * 10, "A", ""]
    assert gap == 0 and 0 < size < 11
    assert size * artwork.text_bounds(lines[0], "c").width == pytest.approx(120)
