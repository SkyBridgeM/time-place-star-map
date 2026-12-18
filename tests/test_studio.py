"""Studio rendering and project compatibility."""

import gzip
import json
from pathlib import Path

import pytest

from time_place_star_map.engine import StarMapEngine

pytest.importorskip("fastapi")
from time_place_star_map import render, studio_api


@pytest.fixture
def api(monkeypatch):
    from fastapi import FastAPI

    app = FastAPI()
    studio_api.register(app, StarMapEngine(), "/")

    def fake_build(event, edition, heading, message, options):
        return {
            "items": [],
            "utc": event.utc_dt.isoformat(),
            "edition": edition,
            "label": event.display_place,
            "heading": heading,
            "message": message,
        }

    monkeypatch.setattr(render, "build", fake_build)
    return next(
        route.endpoint
        for route in app.routes
        if route.path == "/studio/api/{operation}"
    )


def event():
    return dict(
        place="London",
        latitude=51.5,
        longitude=-0.12,
        date="2024-10-27",
        time="01:30",
        timezone="Europe/London",
    )


def test_studio_fold_requires_choice(api):
    req = dict(event=event(), edition="editorial")
    assert api("render", req)["offsets"] == {0: "+01:00", 1: "+00:00"}
    for fold in (0, 1):
        req["event"]["fold"] = fold
        obj = json.loads(gzip.decompress(api("render", req).body))
        assert obj["utc"].startswith(f"2024-10-27T0{fold}:30")
        assert obj["fold"] == fold


@pytest.mark.parametrize("edition", render.EDITIONS)
def test_studio_render_project(api, edition):
    e = dict(event(), time="22:00", display_place="纪念地")
    req = dict(event=e, edition=edition, heading="那一天", message="与你一起")
    result = json.loads(gzip.decompress(api("render", req).body))
    assert (result["label"], result["heading"], result["message"]) == (
        "纪念地",
        "那一天",
        "与你一起",
    )
    assert result["edition"] == edition
    cfg = {"event": e, "studio": {"edition": edition}}
    assert api("open", {"data": json.dumps({"config": cfg})}) == cfg


@pytest.mark.parametrize(
    "values", [dict(latitude=""), dict(date="2024-03-31"), dict(longitude=181)]
)
def test_invalid_observation_fails_before_artwork(api, values):
    response = api("render", {"edition": "archive", "event": dict(event(), **values)})
    assert response.status_code == 422


def test_artwork_assets_in_installation():
    root = Path(studio_api.__file__).parent / "studio"
    assert all(
        (root / name).is_file()
        for name in (
            "index.html",
            "studio.css",
            "studio.js",
            "renderer.js",
            "design.json",
            "cities.json",
            "atlas.png",
            "seasons.png",
        )
    )


@pytest.mark.parametrize(
    "version",
    [
        "1.4.0", "1.4.1", "1.4.2", "1.4.3", "1.5.0", "1.6.0",
        "1.7.0", "1.7.1", "1.8.0", "1.8.1", "1.9.0",
    ],
)
def test_studio_project_import(api, version):
    cfg = {
        "event": event(),
        "studio": {"edition": "archive"},
        "display_metadata": {"title": "相遇"},
    }
    doc = {
        "format": "time-place-star-map",
        "version": version,
        "schema_version": "1.3.0" if version in ("1.4.0", "1.4.1") else "1.4",
        "config": cfg,
    }
    assert api("open", {"data": json.dumps(doc)}) == cfg


def test_reject_non_studio_project(api):
    assert api("open", {"data": json.dumps({"event": event()})}).status_code == 422


@pytest.mark.parametrize("fmt", ["png", "pdf"])
def test_gui_exports_use_file_renderer(api, fmt):
    e = dict(event(), time="20:00")
    response = api(
        "export",
        {"format": fmt, "project": {"event": e, "studio": {"edition": "archive"}}},
    )
    assert response.body.startswith(b"%PDF" if fmt == "pdf" else b"\x89PNG")
