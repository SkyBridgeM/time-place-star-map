"""Shared project validation and artwork generation."""

from .artwork import CELESTIAL_QUALITY, build, lettering_layers, sync_font_caches
from .astronomy import resolve_event
from .engine import StarMapEngine
from .fonts import FONT_STYLES
from .language import LANGUAGES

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
    if cfg["studio"].get("language", "classic") not in LANGUAGES:
        raise ValueError("未知印刷语言。")
    if cfg["studio"].get("font_style", "default") not in FONT_STYLES:
        raise ValueError("未知字体气质。")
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


def render(engine, payload, *, words_only=False, inline_images=True):
    edition = payload.get("edition")
    if edition not in EDITIONS:
        raise ValueError("请指定版式。")
    quality = payload.get("quality", "print")
    if quality not in CELESTIAL_QUALITY:
        raise ValueError("未知渲染质量等级。")
    event, offsets = moment(engine, payload.get("event"))
    if offsets and event.get("fold") is None and not event.get("utc_offset"):
        return {"offsets": offsets}
    resolved = resolve_event({"event": event})
    heading = str(payload.get("heading") or "").strip()
    message = str(payload.get("message") or "")
    message = message.replace("\r\n", "\n").replace("\r", "\n")
    if message.count("\n") > 2:
        raise ValueError("寄语最多 3 行，请减少换行。")
    if len(heading) > 80 or len(message) > 160:
        raise ValueError("标题最多 80 字，寄语最多 160 字（含换行）。")
    language = payload.get("language", "classic")
    if language not in LANGUAGES:
        raise ValueError("未知印刷语言。")
    font_style = payload.get("font_style", "default")
    if font_style not in FONT_STYLES:
        raise ValueError("未知字体气质。")
    options = payload.get("options", {})
    if not isinstance(options, dict) or any(
        k not in ("lines", "labels", "engravings", "moon", "sun", "expanded")
        or not isinstance(v, bool)
        for k, v in options.items()
    ):
        raise ValueError("显示选项无效。")
    with StarMapEngine._global_render_lock:
        sync_font_caches()
        if words_only:
            return lettering_layers(
                resolved, edition, heading, message, language, font_style
            )
        build_options = options | {"language": language}
        if font_style != "default":
            build_options["font_style"] = font_style
        if inline_images and quality == "print":
            result = build(resolved, edition, heading, message, build_options)
        else:
            result = build(
                resolved,
                edition,
                heading,
                message,
                build_options,
                quality=quality,
                inline_images=inline_images,
            )
    result.update(
        timezone=resolved.timezone_name,
        offset=resolved.utc_offset,
        offsets=offsets,
        fold=resolved.fold,
    )
    return result
