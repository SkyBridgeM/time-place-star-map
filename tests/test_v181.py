"""Regression cases from the independent 1.8.0 review."""

import hashlib
from pathlib import Path
from unittest.mock import Mock

import pytest

from time_place_star_map import StarMapEngine, artwork, astronomy, fonts
from time_place_star_map.errors import LocationNotFoundError
from time_place_star_map.export import generate


@pytest.fixture
def client(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from time_place_star_map import studio_api

    monkeypatch.setattr(astronomy, "cache_dir_from_config", lambda cfg: tmp_path)
    monkeypatch.setattr(astronomy, "_progress_listeners", [])
    geocoder = Mock()
    geocoder.geocode.return_value = []
    app = FastAPI()
    studio_api.register(app, StarMapEngine(geocoder=geocoder), "/")
    with TestClient(app) as session:
        yield session, geocoder


def test_search_requires_explicit_online(client):
    session, geocoder = client
    for mode in (None, "auto", "offline", "online"):
        body = {"query": "QA虚构路708号"}
        if mode:
            body["mode"] = mode
        assert session.post("/studio/api/search", json=body).json() == []
        assert geocoder.geocode.call_count == int(mode == "online")


def test_export_cannot_authorize_lookup_from_project():
    geocoder = Mock()
    geocoder.geocode.return_value = []
    engine = StarMapEngine(geocoder=geocoder)
    cfg = {
        "event": {"place": "QA虚构路49号", "date": "2024-01-01", "time": "20:00", "mode": "online"},
        "studio": {"edition": "museum"},
    }
    with pytest.raises(LocationNotFoundError):
        generate(cfg, engine=engine)
    with pytest.raises(ValueError, match="coordinates"):
        generate({"config": cfg}, engine=engine, online=True)
    geocoder.geocode.assert_not_called()
    with pytest.raises(LocationNotFoundError):
        generate(cfg, engine=engine, online=True)
    geocoder.geocode.assert_called_once()


def test_font_integrity_and_retry(client, tmp_path, monkeypatch):
    session, _ = client
    monkeypatch.setattr(astronomy, "cache_status", lambda **kw: {"offline_ready": True})
    spec = next(s for s in fonts.CJK_FONT_SPECS if s["filename"] == "LXGWNeoZhiSong.ttf")
    data = b"test-font"
    monkeypatch.setitem(spec, "size", len(data))
    monkeypatch.setitem(spec, "sha256", hashlib.sha256(data).hexdigest())
    path = tmp_path / "fonts" / spec["filename"]
    path.parent.mkdir()
    path.write_bytes(data)
    assert fonts.cached_cjk_paths("song") == (path,)
    artwork.sync_font_caches()
    assert path in artwork._font_revision
    path.write_bytes(b"X" + data[1:])
    status = session.get("/studio/api/data-status").json()
    assert status["fonts"]["corrupted"] == [path.name]
    assert not fonts.cached_cjk_paths("song")
    artwork.sync_font_caches()
    assert path not in artwork._font_revision

    def fail(progress):
        astronomy._emit(progress, "downloading", path.name, "font", "downloading")
        raise RuntimeError("font download failed")

    monkeypatch.setattr(fonts, "prepare_cjk_fonts", fail)
    status = session.post("/studio/api/prepare-fonts", json={"sync": True}).json()
    assert status["stage"] == "ready" and not status["busy"]
    assert status["fonts"]["error"] == "font download failed"
    assert not status["fonts"]["busy"]
    path.write_bytes(data)
    monkeypatch.setattr(fonts, "prepare_cjk_fonts", lambda progress: {"ready": True})
    status = session.post("/studio/api/prepare-fonts", json={"sync": True}).json()
    assert status["fonts"]["error"] is None
    assert fonts.cached_cjk_paths("song") == (path,)


def test_licenses_in_skill_manifest():
    from scripts.validate_skill import SKILL_FILES

    for family in ("BodoniModa", "EBGaramond", "IBMPlexMono", "Inter"):
        filename = f"time_place_star_map/studio/fonts/{family}-OFL.txt"
        assert filename in SKILL_FILES
        text = (Path(__file__).parents[1] / filename).read_text(encoding="utf-8")
        assert all(term in text for term in ("Copyright", "PREAMBLE", "DISCLAIMER"))
