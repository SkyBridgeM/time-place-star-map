"""Local-only editor routes. Render requests contain data, never local paths."""

import gzip
import json
import logging
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response

from .export import DESIGN, generate
from .render import project_config, render

STUDIO = Path(__file__).with_name("studio")

logger = logging.getLogger(__name__)


def register(app, engine, path):
    @app.get(path, include_in_schema=False)
    def index():
        return FileResponse(
            STUDIO / "index.html", headers={"Cache-Control": "no-store"}
        )

    @app.get("/studio/{asset}", include_in_schema=False)
    def assets(asset: str):
        if asset == "design.js":
            return Response(
                "const {" + ",".join(DESIGN) + "}=" + json.dumps(DESIGN) + ";",
                media_type="text/javascript",
                headers={"Cache-Control": "no-store"},
            )
        if asset not in ("studio.css", "studio.js", "renderer.js"):
            raise HTTPException(404)
        return FileResponse(STUDIO / asset, headers={"Cache-Control": "no-store"})

    @app.post("/studio/api/{operation}", include_in_schema=False)
    def api(operation: str, payload: dict):
        try:
            if operation == "open":
                content = payload.get("data", "")
                if not isinstance(content, str) or len(content) > 1_000_000:
                    raise ValueError("项目文件过大。")
                return project_config(json.loads(content))
            if operation == "search":
                return [
                    c.as_dict()
                    for c in engine.search_locations(str(payload.get("query", "")))
                ]
            if operation == "export":
                fmt = payload.get("format")
                if fmt not in ("png", "pdf"):
                    raise ValueError("Unknown format.")
                data = generate(
                    payload.get("project"), (fmt,), engine=engine, lookup=False
                )[fmt]
                return Response(
                    data,
                    media_type="image/png" if fmt == "png" else "application/pdf",
                    headers={"Cache-Control": "no-store"},
                )
            if operation != "render":
                raise ValueError("未知操作。")
            result = render(engine, payload)
            if "items" not in result:
                return result
            raw = json.dumps(
                result, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode()
            return Response(
                gzip.compress(raw, compresslevel=2),
                media_type="application/json",
                headers={"Content-Encoding": "gzip", "Cache-Control": "no-store"},
            )
        except Exception as exc:
            logger.info("Studio request failed: %s", exc, exc_info=True)
            msg = str(exc)
            if "nonexistent civil time" in msg:
                msg = "夏令时切换跳过了这个时刻，请换一个当地时间。"
            return JSONResponse(
                {"error": msg or "生成失败，请检查输入。"}, status_code=422
            )
