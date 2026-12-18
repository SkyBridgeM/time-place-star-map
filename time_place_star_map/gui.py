"""Optional browser service. Each instance owns its session and textures."""

from __future__ import annotations

from hmac import compare_digest
from urllib.parse import urlsplit

from .engine import StarMapEngine
from .errors import GUIUnavailableError

try:
    from fastapi import FastAPI, Request
    from fastapi.responses import Response
except ImportError:
    FastAPI = None

GUI_AVAILABLE = FastAPI is not None


def create_app(engine: StarMapEngine | None = None, *, page_path="/", token=None,
               allow_remote=False):
    if not GUI_AVAILABLE:
        raise GUIUnavailableError("Install requirements-gui.txt for browser mode.")
    from app import is_loopback_host
    from .studio_api import register

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def local_session(request: Request, call_next):
        hosts = request.headers.getlist("host")
        origins = request.headers.getlist("origin")
        if len(hosts) != 1 or len(origins) > 1:
            return Response(status_code=403)
        host = hosts[0].lower()
        try:
            parsed = urlsplit("//" + host)
            name = parsed.hostname or ""
            authority = f"[{name}]" if ":" in name else name
            if parsed.port is not None:
                authority += f":{parsed.port}"
        except ValueError:
            return Response(status_code=403)
        if host != authority or (not allow_remote and not is_loopback_host(name)):
            return Response(status_code=403)
        if origins and origins[0].lower() != "http://" + host:
            return Response(status_code=403)
        if token and request.scope["path"].startswith(("/studio/api/", "/studio/texture/")):
            supplied = request.headers.get("authorization", "")
            if not compare_digest(supplied.encode(), f"Bearer {token}".encode()):
                return Response(status_code=401)
        return await call_next(request)

    register(app, engine or StarMapEngine(), page_path)
    return app
