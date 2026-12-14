"""Register the local Star Map Studio without starting a server."""

from __future__ import annotations

from typing import Any

from .engine import StarMapEngine
from .errors import GUIUnavailableError

try:  # Keep core/CLI imports usable without the optional GUI dependency.
    from nicegui import app, ui

    NICEGUI_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on selected environment
    app = None  # type: ignore[assignment]
    ui = None  # type: ignore[assignment]
    NICEGUI_AVAILABLE = False


APP_TITLE = "TIME & PLACE STAR MAP"
_PAGE_REGISTERED = False


def _require_nicegui() -> None:
    if not NICEGUI_AVAILABLE:
        raise GUIUnavailableError(
            "NiceGUI is not installed. Install the optional GUI dependencies with “python -m pip install -r requirements-gui.txt”."
        )


def create_app(
    engine: StarMapEngine | None = None,
    *,
    page_path: str = "/",
) -> Any:
    """Register and return the NiceGUI app without starting a server.

    ``ui.run`` belongs in ``app.py`` so embedding applications can configure
    the host, port, and native/browser mode themselves.
    """

    _require_nicegui()
    global _PAGE_REGISTERED
    if not _PAGE_REGISTERED:
        from .studio_api import register

        register(app, engine or StarMapEngine(), page_path)
        _PAGE_REGISTERED = True
    return app
