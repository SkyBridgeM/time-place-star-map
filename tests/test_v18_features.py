"""Tests for v1.8.0: tiered Celestial textures, offline cache status, and offline city lookup."""

from __future__ import annotations

import gzip
import hashlib
import json
from io import BytesIO
from zoneinfo import ZoneInfo

import pytest
from PIL import Image

from time_place_star_map import artwork, astronomy, cities, mirrors
from time_place_star_map.engine import StarMapEngine
from time_place_star_map.errors import AmbiguousLocationError


# --- 1. Tiered Celestial textures & print-safe SVG/export ---


def test_celestial_texture_tiers_and_cache():
    artwork.clear_texture_cache()
    pole_a = (0.123456789, -0.456789123, 0.881234567)
    pole_b = (-0.5, 0.5, 0.707106781)

    thumb_bytes = artwork.celestial_texture_jpeg(pole_a, "thumb")
    preview_bytes = artwork.celestial_texture_jpeg(pole_a, "preview")
    assert artwork.celestial_texture_jpeg(pole_a, "thumb") is thumb_bytes
    assert artwork.celestial_texture_jpeg(pole_b, "thumb") != thumb_bytes

    with Image.open(BytesIO(thumb_bytes)) as im:
        assert im.size == (640, 640)
    with Image.open(BytesIO(preview_bytes)) as im:
        assert im.size == (1200, 1200)


def test_preview_cache_does_not_evict_print_cache(monkeypatch):
    artwork.clear_texture_cache()
    calls = []

    def fake_encode(pole_key, quality):
        calls.append((pole_key, quality))
        return f"{pole_key}:{quality}".encode()

    monkeypatch.setattr(artwork, "_encode_celestial_jpeg", fake_encode)
    pole_main = (0.1, 0.2, 0.974679434)
    first_print = artwork.celestial_texture_jpeg(pole_main, "print")
    # Fill preview cache well past its limit
    for i in range(20):
        artwork.celestial_texture_jpeg((round(i * 0.01, 6), 0.1, 0.9), "thumb")
    # Print entry must still be cached!
    assert artwork.celestial_texture_jpeg(pole_main, "print") is first_print
    assert calls.count((pole_main, "print")) == 1


def test_studio_api_external_textures_expose_print_tier_without_polluting():
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from time_place_star_map import studio_api

    app = FastAPI()
    studio_api.register(app, StarMapEngine(), "/")
    client = TestClient(app)

    payload = {
        "event": {
            "place": "Sydney",
            "display_place": "Sydney",
            "latitude": -33.86,
            "longitude": 151.21,
            "timezone": "Australia/Sydney",
            "date": "2024-07-18",
            "time": "21:00",
        },
        "edition": "celestial",
        "heading": "Southern Sky",
        "message": "那一夜 · Just us",
        "language": "both",
        "quality": "thumb",
        "external_textures": True,
        "options": {"moon": True, "sun": False},
    }
    res = client.post("/studio/api/render", json=payload)
    assert res.status_code == 200
    data = res.json()
    img_items = [item for item in data["items"] if item and item[0] == "img"]
    assert len(img_items) == 1
    thumb_url, preview_url, print_url = img_items[0][5], img_items[0][6], img_items[0][7]
    assert thumb_url.startswith("/studio/texture/")
    assert preview_url.startswith("/studio/texture/")
    assert print_url.startswith("/studio/texture/")
    assert len({thumb_url, preview_url, print_url}) == 3

    # Verify thumb is 640x640, preview is 1200x1200, and print is full 5050x5050
    r_thumb = client.get(thumb_url)
    assert r_thumb.status_code == 200
    with Image.open(BytesIO(r_thumb.content)) as im:
        assert im.size == (640, 640)

    r_prev = client.get(preview_url)
    assert r_prev.status_code == 200
    with Image.open(BytesIO(r_prev.content)) as im:
        assert im.size == (1200, 1200)

    r_print = client.get(print_url)
    assert r_print.status_code == 200
    with Image.open(BytesIO(r_print.content)) as im:
        assert im.size == (5050, 5050)


# --- 2. Isolated cache status, stages, corruption & offline recovery ---


def test_isolated_cache_status_stages_corruption_and_retry(monkeypatch, tmp_path):
    monkeypatch.delenv("TPSM_MIRROR", raising=False)
    fake_data = b"star-map-verified-payload-" * 80
    fake_sha = hashlib.sha256(fake_data).hexdigest()
    fake_prefix = hashlib.sha256(fake_data[: len(fake_data) // 2]).hexdigest()

    # Empty isolated cache
    empty = astronomy.cache_status(tmp_path)
    assert empty["offline_ready"] is False
    assert empty["ready_count"] == 0
    assert len(empty["missing"]) == 3
    assert empty["corrupted"] == []

    # Prepare one verified file via _verified_file and capture stage events
    events = []
    sources = ("https://mirror-a.example/file.bin", "https://mirror-b.example/file.bin")
    target = tmp_path / "skyfield" / "test.bin"
    other_valid = tmp_path / "skyfield" / "keep_me.bin"
    other_valid.parent.mkdir(parents=True, exist_ok=True)
    other_valid.write_bytes(b"valid-sibling-file")

    monkeypatch.setattr(mirrors, "order", lambda *a, **kw: (list(sources), 1000.0))
    monkeypatch.setattr(mirrors, "remember", lambda *a, **kw: None)
    monkeypatch.setattr(
        astronomy.urllib.request, "urlopen", lambda req, timeout=30: BytesIO(fake_data)
    )

    astronomy._verified_file(
        target,
        sources,
        fake_sha,
        len(fake_data),
        fake_prefix,
        label="测试数据",
        progress=events.append,
    )
    stages = [e["stage"] for e in events]
    assert "checking" in stages
    assert "probing" in stages
    assert "downloading" in stages
    assert "verifying" in stages
    assert stages[-1] == "ready"

    # Existing valid file offline -> succeeds with zero network
    def offline(*args, **kwargs):
        raise OSError("network disabled")

    monkeypatch.setattr(astronomy.urllib.request, "urlopen", offline)
    offline_events = []
    astronomy._verified_file(
        target,
        sources,
        fake_sha,
        len(fake_data),
        fake_prefix,
        label="测试数据",
        progress=offline_events.append,
    )
    assert [e["stage"] for e in offline_events] == ["checking", "ready"]

    # Corrupt the file while offline -> raises clear message, keeps sibling intact
    target.write_bytes(b"corrupted-bytes")
    with pytest.raises(RuntimeError) as exc_info:
        astronomy._verified_file(
            target,
            sources,
            fake_sha,
            len(fake_data),
            fake_prefix,
            label="测试数据",
        )
    assert "test.bin" in str(exc_info.value)
    assert "损坏" in str(exc_info.value)
    assert other_valid.read_bytes() == b"valid-sibling-file"

    # Retry once network is restored -> repairs corrupted file
    monkeypatch.setattr(
        astronomy.urllib.request, "urlopen", lambda req, timeout=30: BytesIO(fake_data)
    )
    astronomy._verified_file(
        target,
        sources,
        fake_sha,
        len(fake_data),
        fake_prefix,
        label="测试数据",
    )
    assert target.read_bytes() == fake_data
    assert other_valid.read_bytes() == b"valid-sibling-file"

    # Global progress listener receives events even without explicit progress arg
    global_events = []
    astronomy.add_progress_listener(global_events.append)
    try:
        astronomy._verified_file(
            target, sources, fake_sha, len(fake_data), fake_prefix, label="全局监听"
        )
    finally:
        astronomy.remove_progress_listener(global_events.append)
    assert [e["stage"] for e in global_events] == ["checking", "ready"]


def test_studio_data_status_endpoint(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from time_place_star_map import studio_api

    monkeypatch.setattr(astronomy, "cache_dir_from_config", lambda cfg: tmp_path)
    app = FastAPI()
    studio_api.register(app, StarMapEngine(), "/")
    client = TestClient(app)

    res = client.get("/studio/api/data-status")
    assert res.status_code == 200
    body = res.json()
    assert body["offline_ready"] is False
    assert body["ready_count"] == 0
    assert body["stage"] == "needs_data"
    assert len(body["missing"]) == 3


# --- 3. Offline common cities, homonyms, privacy, and DST ---


def test_offline_cities_dataset_integrity_and_metadata():
    meta = cities.dataset_metadata()
    assert meta["version"]
    assert meta["license"]
    assert meta["attribution"]
    assert int(meta["count"]) >= 100

    for entry in cities._dataset()["cities"]:
        assert -90 <= float(entry["lat"]) <= 90
        assert -180 <= float(entry["lon"]) <= 180
        ZoneInfo(entry["tz"])


@pytest.mark.parametrize(
    ("query", "expected_tz"),
    [
        ("上海", "Asia/Shanghai"),
        ("上海市", "Asia/Shanghai"),
        ("中国上海", "Asia/Shanghai"),
        ("Shanghai", "Asia/Shanghai"),
        ("北京", "Asia/Shanghai"),
        ("北京市", "Asia/Shanghai"),
        ("Beijing", "Asia/Shanghai"),
        ("杭州市", "Asia/Shanghai"),
        ("东京", "Asia/Tokyo"),
        ("东京都", "Asia/Tokyo"),
        ("日本东京", "Asia/Tokyo"),
        ("Tokyo", "Asia/Tokyo"),
        ("巴黎", "Europe/Paris"),
        ("Paris", "Europe/Paris"),
        ("悉尼", "Australia/Sydney"),
        ("Sydney", "Australia/Sydney"),
    ],
)
def test_major_cities_resolve_offline_without_network(monkeypatch, query, expected_tz):
    def fail_online(*args, **kwargs):
        raise AssertionError("Nominatim should not be called for offline city hits")

    monkeypatch.setattr("geopy.geocoders.Nominatim", fail_online)
    engine = StarMapEngine()
    hits = engine.search_locations(query, mode="offline")
    assert hits
    assert all(c.source == "OfflineCities" for c in hits)
    assert any(c.timezone == expected_tz for c in hits)


@pytest.mark.parametrize("query", ["Paris", "巴黎", "Sydney", "悉尼", "Cambridge", "London", "Portland"])
def test_homonymous_cities_disambiguated_offline(query):
    engine = StarMapEngine()
    hits = engine.search_locations(query, mode="offline")
    assert len(hits) >= 2
    assert len({c.timezone for c in hits}) >= 2
    with pytest.raises(AmbiguousLocationError):
        engine.resolve_location(query)


def test_disambiguated_query_narrows_to_single_city():
    engine = StarMapEngine()
    paris_fr = engine.search_locations("Paris, France", mode="offline")
    assert len(paris_fr) == 1
    assert paris_fr[0].timezone == "Europe/Paris"

    paris_tx = engine.search_locations("Paris, Texas", mode="offline")
    assert len(paris_tx) == 1
    assert paris_tx[0].timezone == "America/Chicago"


def test_private_address_not_sent_online_in_offline_mode(monkeypatch):
    def fail_online(*args, **kwargs):
        raise AssertionError("Private address must not be sent to Nominatim in offline mode")

    monkeypatch.setattr("geopy.geocoders.Nominatim", fail_online)
    engine = StarMapEngine()
    assert engine.search_locations("上海市静安区某某小区3号楼502室", mode="offline") == []


def test_offline_city_dst_repeated_and_skipped_times():
    engine = StarMapEngine()
    paris = engine.search_locations("Paris, France", mode="offline")[0]
    # Repeated time: 2024-10-27 02:30 Europe/Paris
    offsets = engine.repeated_time_offsets("2024-10-27", "02:30", paris.timezone)
    assert offsets == {0: "+02:00", 1: "+01:00"}

    # Skipped time: 2024-03-31 02:30 Europe/Paris must raise, never silently shift
    with pytest.raises(ValueError, match="nonexistent civil time"):
        astronomy.parse_local_datetime("2024-03-31", "02:30", paris.timezone)

    # Southern hemisphere DST repeated time: Sydney 2024-04-07 02:30
    sydney = engine.search_locations("Sydney, Australia", mode="offline")[0]
    syd_offsets = engine.repeated_time_offsets("2024-04-07", "02:30", sydney.timezone)
    assert syd_offsets == {0: "+11:00", 1: "+10:00"}


# --- 4. Bundled Latin OFL fonts & curated font_style presets ---


def test_bundled_latin_ofl_fonts_present_and_presets_render():
    from time_place_star_map import fonts

    for key in ("b", "i", "d", "D", "h", "H", "m"):
        p = fonts.bundled_latin_path(key)
        assert p is not None and p.is_file(), key

    ev = astronomy.resolve_event(
        {
            "event": {
                "place": "Shanghai",
                "display_place": "上海",
                "latitude": 31.23,
                "longitude": 121.47,
                "timezone": "Asia/Shanghai",
                "date": "2024-01-01",
                "time": "20:00",
            }
        }
    )
    rendered = {}
    for style in fonts.FONT_STYLES:
        out = artwork.lettering_layers(ev, "museum", "星河入梦", "那天，我们一起抬头看星星。", "zh", style)
        assert out["items"]
        rendered[style] = out["items"][0][1]
    # Different font styles should produce distinct glyph outlines
    assert len(set(rendered.values())) >= 2


def test_cjk_font_status_reports_missing_in_isolated_cache(tmp_path):
    from time_place_star_map import fonts

    status = fonts.cjk_font_status(tmp_path)
    assert status["ready"] is False
    assert status["ready_count"] == 0
    assert status["total_count"] == 7

