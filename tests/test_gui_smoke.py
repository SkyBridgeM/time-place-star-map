from __future__ import annotations

import importlib

import pytest


def test_gui_module_imports_without_starting_server() -> None:
    gui = importlib.import_module("time_place_star_map.gui")
    assert hasattr(gui, "create_app")
    assert hasattr(gui, "GUI_AVAILABLE")


@pytest.mark.skipif(
    not importlib.util.find_spec("fastapi"),
    reason="FastAPI is an optional dependency for the core test environment",
)
def test_fastapi_application_construction() -> None:
    from time_place_star_map.engine import StarMapEngine
    from time_place_star_map.gui import create_app

    application = create_app(StarMapEngine())
    assert create_app() is not application
    paths = {route.path for route in application.routes}
    assert {"/", "/studio/api/{operation}"} <= paths
    assert "/classic" not in paths
    from time_place_star_map.studio_api import STUDIO

    html = (STUDIO / "index.html").read_text(encoding="utf-8")
    assert "/classic" not in html
    assert 'id="open"' in html
