"""Shared project validation and artwork generation."""

from .artwork import build
from .astronomy import resolve_event
from .engine import StarMapEngine

EDITIONS = ("museum", "editorial", "celestial", "archive")


def project_config(doc):
    if (
        not isinstance(doc, dict)
        or doc.get("format", "time-place-star-map") != "time-place-star-map"
    ):
        raise ValueError("Invalid Star Map project.")
    cfg = doc.get("config", doc)
    if (
        not isinstance(cfg, dict)
        or not isinstance(cfg.get("event"), dict)
        or not isinstance(cfg.get("studio"), dict)
    ):
        raise ValueError(
            "Expected a Studio 1.4 project with event and studio settings."
        )
    if cfg["studio"].get("edition") not in EDITIONS:
        raise ValueError("Unknown Studio edition.")
    return cfg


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


def render(engine, payload):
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
    if not isinstance(options, dict) or any(
        k not in ("lines", "labels", "engravings", "moon", "sun")
        or not isinstance(v, bool)
        for k, v in options.items()
    ):
        raise ValueError("显示选项无效。")
    with StarMapEngine._global_render_lock:
        result = build(resolved, edition, heading, message, options)
    result.update(
        timezone=resolved.timezone_name,
        offset=resolved.utc_offset,
        offsets=offsets,
        fold=resolved.fold,
    )
    return result
