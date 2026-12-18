"""1.5 regression tests for sky reuse and the common print lettering layer."""

from functools import lru_cache

import pytest

from time_place_star_map import artwork, astronomy
from time_place_star_map.engine import StarMapEngine
from time_place_star_map.render import EDITIONS, render

EVENT = {
    "place": "London",
    "latitude": 51.5,
    "longitude": -0.12,
    "date": "2024-10-27",
    "time": "01:30",
    "timezone": "Europe/London",
    "fold": 0,
}


def test_observation_identity_and_eviction(tmp_path, monkeypatch):
    monkeypatch.setattr(astronomy, "cache_dir_from_config", lambda cfg: tmp_path)
    for name in [
        "skyfield/de440s.bsp",
        "skyfield/hip_main.dat",
        f"stellarium/western-{astronomy.STELLARIUM_COMMIT}.json",
    ]:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.touch()

    @lru_cache(maxsize=artwork.projected_sky.cache_info().maxsize)
    def sky(key):
        return object()

    monkeypatch.setattr(artwork, "projected_sky", sky)

    def get(**changes):
        return artwork.sky_for(astronomy.resolve_event({"event": EVENT | changes}))

    first = get()
    assert get(display_place="印刷地名", time_precision="approximate") is first
    assert get(time="01:30:00") is first
    assert get(fold=None, utc_offset="+01:00") is first
    for changes in [
        {"date": "2024-10-28"},
        {"time": "01:30:01"},
        {"fold": 1},
        {"latitude": 51.50000001},
        {"longitude": -0.12000001},
        {"timezone": "Europe/Paris"},
        {"timezone": "Europe/Dublin"},
    ]:
        assert get(**changes) is not first
    assert get() is first
    path.write_text("changed", encoding="utf-8")
    assert get() is not first
    for i in range(10):
        get(latitude=i)
    assert sky.cache_info().currsize == 8
    StarMapEngine().clear_caches()
    assert sky.cache_info().currsize == 0


@pytest.mark.parametrize("edition", EDITIONS)
def test_words_have_no_sky_dependency(monkeypatch, edition):
    monkeypatch.setattr(artwork, "sky_for", lambda _: pytest.fail("sky recomputed"))
    payload = {
        "event": EVENT | {"display_place": "伦敦　桥"},
        "edition": edition,
        "heading": "星河 London",
        "message": "看见你，See you.",
    }
    result = render(StarMapEngine(), payload, words_only=True)
    assert set(result["min_scale"]) == {"标题", "寄语", "印刷地名"}
    assert all(t[0] == "path" and t[1] and "inf" not in t[1] for t in result["items"])
    with pytest.raises(ValueError, match="160"):
        render(StarMapEngine(), payload | {"message": "星" * 161}, words_only=True)


def test_glyph_runs_and_missing_face():
    key = ("d", "book")
    assert artwork.font_for(key, "A") == artwork.font_files()["d"]
    assert artwork.supports(artwork.font_for(key, "星"), "星")
    with pytest.raises(astronomy.FontCoverageError, match="U\\+10FFFF"):
        artwork.font_for(key, chr(0x10FFFF))


def test_shared_projection_and_print_paths():
    cache = astronomy.cache_dir_from_config({})
    if not all(
        (cache / name).exists()
        for name in [
            "skyfield/de440s.bsp",
            "skyfield/hip_main.dat",
            f"stellarium/western-{astronomy.STELLARIUM_COMMIT}.json",
        ]
    ):
        pytest.skip("Needs local astronomy data")
    engine = StarMapEngine()
    engine.clear_caches()
    base = {
        "event": EVENT | {"time": "12:00"},
        "heading": "同一片天空 Sky",
        "message": "与你一起",
        "edition": "editorial",
        "options": {"sun": True},
    }
    first = render(engine, base)
    other = render(engine, base | {"edition": "archive", "options": {"sun": False}})
    assert "Sun" in first["bodies"] and "Sun" not in other["bodies"]
    assert first["stars"] == other["stars"]
    req = base | {
        "heading": "新标题",
        "message": "New message",
        "event": base["event"] | {"display_place": "伦敦"},
    }
    words = render(engine, req, words_only=True)
    final = render(engine, req)
    assert first["bodies"] == final["bodies"]
    assert (
        first["items"][: -first["word_count"]] == final["items"][: -final["word_count"]]
    )
    assert words["items"] == final["items"][-final["word_count"] :]
    assert words["min_scale"] == final["min_scale"]
    info = artwork.projected_sky.cache_info()
    assert (info.misses, info.hits) == (1, 2)


@pytest.mark.parametrize("edition", EDITIONS)
def test_manual_message_preview(edition, monkeypatch):
    engine = StarMapEngine()
    payload = {"event": EVENT, "edition": edition}
    lines = ["First", "", "最后一行"]
    original = artwork.positioned_text
    drawn = []

    def capture(x, text, size, *args):
        if text in lines:
            drawn.append((text, size))
        return original(x, text, size, *args)

    monkeypatch.setattr(artwork, "positioned_text", capture)
    def preview(message):
        return render(engine, payload | {"message": message}, words_only=True)

    result = preview("\r\n".join(lines))
    assert [text for text, _ in drawn] == [lines[0], lines[2]]
    assert drawn[0][1] == drawn[1][1]
    assert result == preview("\n".join(lines))
    assert result != preview("First\n最后一行")
    assert preview("W" * 158 + "\nX")["min_scale"]["寄语"] > 0.5
    with pytest.raises(ValueError, match="最多 3 行"):
        preview("一\n二\n三\n四")
    with pytest.raises(ValueError, match="160"):
        preview("W" * 159 + "\nX")
