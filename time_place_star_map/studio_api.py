"""Local-only editor routes. Render requests contain data, never local paths."""

import gzip
import hashlib
import json
import logging
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock, Thread

from fastapi import HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response

from . import astronomy, fonts
from .artwork import CELESTIAL_QUALITY, celestial_texture_jpeg
from .engine import StarMapEngine
from .export import DESIGN, generate
from .render import project_config, render

STUDIO = Path(__file__).with_name("studio")
MAX_TEXTURE_TOKENS = 32

logger = logging.getLogger(__name__)


def register(app, engine, path):
    textures: OrderedDict[str, tuple[tuple[float, float, float], str]] = OrderedDict()
    texture_lock = Lock()
    data_lock = Lock()
    data_state: dict[str, object] = {
        "busy": False,
        "stage": "idle",
        "message": "",
        "dataset": None,
        "label": None,
        "downloaded": None,
        "total": None,
        "error": None,
    }

    font_state = {"busy": False, "message": "", "error": None}
    transfers = {}
    font_datasets = {s["filename"] for s in fonts.CJK_FONT_SPECS} | {"fandol.tar.xz"}

    def apply_progress(event: dict, *, from_prepare: bool = False) -> None:
        if event.get("dataset") in font_datasets:
            return
        stage = str(event.get("stage") or "checking")
        active_stages = ("checking", "probing", "downloading", "verifying")
        with data_lock:
            data_state.update(
                busy=True if from_prepare else (stage in active_stages),
                stage=stage,
                message=event.get("message", ""),
                dataset=event.get("dataset"),
                label=event.get("label"),
                downloaded=event.get("downloaded"),
                total=event.get("total"),
                error=event.get("message") if stage == "error" else None,
            )

    @asynccontextmanager
    async def lifespan(app):
        astronomy.add_progress_listener(apply_progress)
        try:
            yield
        finally:
            astronomy.remove_progress_listener(apply_progress)

    app.router.lifespan_context = lifespan

    def snapshot_data_status() -> dict:
        status = astronomy.cache_status(verify_hash=True)
        font_status = fonts.cjk_font_status(verify_hash=True)
        with data_lock:
            live = dict(data_state)
            font_status.update(font_state, transfers=list(transfers.values()))
        if not live["busy"]:
            if status["offline_ready"]:
                live["stage"] = "ready"
                live["message"] = "天文数据已就绪，可离线计算星位"
                live["error"] = None
            elif live["error"]:
                live["stage"] = "error"
            else:
                live["stage"] = "needs_data"
                parts = []
                if status["missing"]:
                    parts.append("缺少：" + "、".join(status["missing"]))
                if status["corrupted"]:
                    parts.append("校验失败：" + "、".join(status["corrupted"]))
                live["message"] = "；".join(parts) or "需要准备天文数据"
        return {**status, **live, "fonts": font_status}

    def run_prepare_fonts() -> None:
        def on_progress(event: dict) -> None:
            with data_lock:
                key = event["dataset"]
                if event["stage"] in ("ready", "error"):
                    transfers.pop(key, None)
                else:
                    transfers[key] = event

        try:
            status = fonts.prepare_cjk_fonts(progress=on_progress)
            if not status["ready"]:
                raise ValueError("中文字体包校验未通过，请重试。")
        except Exception as exc:
            with data_lock:
                transfers.clear()
                font_state.update(busy=False, error=str(exc), message="")
        else:
            with data_lock:
                transfers.clear()
                font_state.update(busy=False, error=None, message="")

    def run_prepare_data() -> None:
        def on_progress(event: dict) -> None:
            apply_progress(event, from_prepare=True)

        try:
            astronomy.prepare_data(progress=on_progress)
            with data_lock:
                data_state.update(
                    busy=False,
                    stage="ready",
                    message="天文数据已就绪，可离线计算星位",
                    error=None,
                )
        except Exception as exc:
            with data_lock:
                data_state.update(
                    busy=False,
                    stage="error",
                    message=str(exc),
                    error=str(exc),
                )

    def register_texture(pole_key: tuple[float, float, float], quality: str) -> str:
        token = hashlib.sha256(f"{pole_key!r}:{quality}".encode()).hexdigest()[:16]
        with texture_lock:
            textures[token] = (pole_key, quality)
            textures.move_to_end(token)
            while len(textures) > MAX_TEXTURE_TOKENS:
                textures.popitem(last=False)
        return f"/studio/texture/{token}"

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

    @app.get("/studio/texture/{token}", include_in_schema=False)
    def texture(token: str):
        with texture_lock:
            entry = textures.get(token)
            if entry is not None:
                textures.move_to_end(token)
        if entry is None:
            raise HTTPException(404, detail="纹理缓存已过期，请重新生成。")
        pole_key, quality = entry
        with StarMapEngine._global_render_lock:
            data = celestial_texture_jpeg(pole_key, quality)
        return Response(
            data,
            media_type="image/jpeg",
            headers={"Cache-Control": "private, max-age=3600, immutable"},
        )

    @app.get("/studio/api/data-status", include_in_schema=False)
    def data_status():
        return JSONResponse(
            snapshot_data_status(), headers={"Cache-Control": "no-store"}
        )

    @app.post("/studio/api/{operation}", include_in_schema=False)
    def api(operation: str, payload: dict):
        try:
            if operation == "prepare-fonts":
                with data_lock:
                    already_busy = font_state["busy"]
                    if not already_busy:
                        font_state.update(busy=True, message="正在检查开源中文字体包…", error=None)
                if not already_busy:
                    if payload.get("sync"):
                        run_prepare_fonts()
                    else:
                        Thread(target=run_prepare_fonts, daemon=True).start()
                return JSONResponse(
                    snapshot_data_status(), headers={"Cache-Control": "no-store"}
                )
            if operation == "prepare-data":
                with data_lock:
                    already_busy = bool(data_state["busy"])
                    if not already_busy:
                        data_state.update(
                            busy=True,
                            stage="checking",
                            message="正在检查本地天文数据…",
                            dataset=None,
                            label=None,
                            downloaded=None,
                            total=None,
                            error=None,
                        )
                if not already_busy:
                    if payload.get("sync"):
                        run_prepare_data()
                    else:
                        Thread(target=run_prepare_data, daemon=True).start()
                return JSONResponse(
                    snapshot_data_status(), headers={"Cache-Control": "no-store"}
                )
            if operation == "open":
                content = payload.get("data", "")
                if not isinstance(content, str) or len(content) > 1_000_000:
                    raise ValueError("项目文件过大。")
                return project_config(json.loads(content))
            if operation == "search":
                mode = str(payload.get("mode") or "offline")
                return [
                    c.as_dict()
                    for c in engine.search_locations(
                        str(payload.get("query", "")), mode=mode
                    )
                ]
            if operation == "export":
                fmt = payload.get("format")
                if fmt not in ("png", "pdf", "svg"):
                    raise ValueError("Unknown format.")
                data = generate(
                    payload.get("project"), (fmt,), engine=engine, lookup=False
                )[fmt]
                return Response(
                    data,
                    media_type={"png": "image/png", "pdf": "application/pdf", "svg": "image/svg+xml"}[fmt],
                    headers={"Cache-Control": "no-store"},
                )
            if operation not in ("render", "words"):
                raise ValueError("未知操作。")
            external = bool(payload.get("external_textures")) and operation == "render"
            result = render(
                engine,
                payload,
                words_only=operation == "words",
                inline_images=not external,
            )
            if "items" not in result:
                return result
            pole_key = result.pop("celestial_pole", None)
            if external and pole_key is not None:
                quality = payload.get("quality", "print")
                if quality not in CELESTIAL_QUALITY:
                    quality = "print"
                thumb_url = register_texture(pole_key, "thumb")
                preview_url = register_texture(pole_key, "preview")
                print_url = register_texture(pole_key, "print")
                initial_url = {
                    "thumb": thumb_url,
                    "preview": preview_url,
                    "print": print_url,
                }[quality]
                for item in result["items"]:
                    if item and item[0] == "img" and item[5] is None:
                        item[5] = initial_url
                        item.extend([preview_url, print_url])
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
