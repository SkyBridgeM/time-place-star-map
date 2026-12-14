"""Local-only editor routes. Render requests contain data, never local paths."""

import gzip
import json
import logging
from pathlib import Path

import yaml
from fastapi import HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response

from scripts.render_star_map import resolve_event

from .artwork import build
from .engine import StarMapEngine

STUDIO = Path(__file__).with_name("studio")
EDITIONS = ("museum", "editorial", "celestial", "archive")
logger = logging.getLogger(__name__)


def moment(engine, fields):
    if not isinstance(fields, dict):
        raise ValueError("请输入观测地点、日期和时间。")
    place = str(fields.get("place") or "").strip()
    if (
        not place
        or fields.get("latitude") in (None, "")
        or fields.get("longitude") in (None, "")
    ):
        raise ValueError("请输入地点和经纬度，或选择搜索结果。")
    location = engine.confirm_location(
        latitude=float(fields["latitude"]),
        longitude=float(fields["longitude"]),
        display_name=place,
        query=place,
        timezone=fields.get("timezone") or None,
    )
    event = location.as_event_fields()
    for key in (
        "date",
        "time",
        "fold",
        "utc_offset",
        "time_precision",
        "display_place",
    ):
        if fields.get(key) not in (None, ""):
            event[key] = fields[key]
    event["display_place"] = str(event.get("display_place") or place).strip()
    if len(event["display_place"]) > 120:
        raise ValueError("请缩短印刷地名。")
    offsets = engine.repeated_time_offsets(
        event.get("date"), event.get("time"), location.timezone
    )
    return event, offsets


def register(app, engine, path):
    @app.get(path, include_in_schema=False)
    def index():
        return FileResponse(
            STUDIO / "index.html", headers={"Cache-Control": "no-store"}
        )

    @app.get("/studio/{asset}", include_in_schema=False)
    def assets(asset: str):
        if asset not in ("studio.css", "studio.js"):
            raise HTTPException(404)
        return FileResponse(STUDIO / asset, headers={"Cache-Control": "no-store"})

    @app.post("/studio/api/{operation}", include_in_schema=False)
    def api(operation: str, payload: dict):
        try:
            if operation == "open":
                content = payload.get("data", "")
                if not isinstance(content, str) or len(content) > 1_000_000:
                    raise ValueError("项目文件过大。")
                doc = yaml.safe_load(content)
                if not isinstance(doc, dict) or doc.get("format") not in (
                    None,
                    "time-place-star-map",
                ):
                    raise ValueError("无法识别项目格式。")
                cfg = doc.get("config", doc)
                if not isinstance(cfg, dict) or not isinstance(cfg.get("event"), dict):
                    raise ValueError("项目缺少观测信息。")
                return json.loads(json.dumps(cfg, default=str, allow_nan=False))
            if operation == "search":
                return [
                    c.as_dict()
                    for c in engine.search_locations(str(payload.get("query", "")))
                ]
            if operation != "render":
                raise ValueError("未知操作。")
            edition = payload.get("edition")
            if edition not in EDITIONS:
                raise ValueError("请指定版式。")
            event, offsets = moment(engine, payload.get("event"))
            if offsets and event.get("fold") is None and not event.get("utc_offset"):
                return {"offsets": offsets}
            resolved = resolve_event({"event": event})
            heading = str(payload.get("heading") or "").strip()
            message = str(payload.get("message") or "")
            if len(heading) > 80 or len(message) > 160 or "\n" in message:
                raise ValueError("请使用 80 字以内标题及 160 字以内单行寄语。")
            options = payload.get("options", {})
            if not isinstance(options, dict):
                raise ValueError("显示选项无效。")
            with StarMapEngine._global_render_lock:
                result = build(resolved, edition, heading, message, options)
            result.update(
                timezone=resolved.timezone_name,
                offset=resolved.utc_offset,
                offsets=offsets,
                fold=resolved.fold,
            )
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
