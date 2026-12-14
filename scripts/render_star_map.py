#!/usr/bin/env python3
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import platform
import shutil
import struct
import sys
import urllib.request
import warnings
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
import re
from typing import Any
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Rectangle
from matplotlib.font_manager import FontProperties
from matplotlib.text import Text
from matplotlib.transforms import Bbox
import numpy as np
import pandas as pd
import yaml
from geopy.geocoders import Nominatim
from timezonefinder import TimezoneFinder

from skyfield import almanac
from skyfield.api import Loader, Star, wgs84, load_file
from skyfield.data import hipparcos
from fontTools.ttLib import TTCollection, TTFont

try:
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import RectangleObject
except ImportError:  # pragma: no cover - exercised by preflight/install checks
    PdfReader = None
    PdfWriter = None
    RectangleObject = None


SKILL_ROOT = Path(__file__).resolve().parents[1]
# Wheels keep the YAML files inside the application namespace.
if (SKILL_ROOT / "time_place_star_map" / "assets" / "museum-style.yaml").is_file():
    SKILL_ROOT = SKILL_ROOT / "time_place_star_map"
STYLE_PATH = SKILL_ROOT / "assets" / "museum-style.yaml"
STYLE_PRESETS_PATH = SKILL_ROOT / "assets" / "style-presets.yaml"
STYLE_PRESET_NAMES = ("framed", "minimal", "archive")
DEFAULT_STYLE_PRESET = "framed"
RENDERER_VERSION = "1.3.0"
SCHEMA_VERSION = "1.3.0"

STELLARIUM_COMMIT = "014fbb5e59233d133c22f9811af96b67d05a95c9"
STELLARIUM_CONSTELLATIONS_URL = (
    "https://raw.githubusercontent.com/Stellarium/stellarium-skycultures/"
    f"{STELLARIUM_COMMIT}/western/index.json"
)

PAPER_MM = {
    "A4": (210.0, 297.0),
    "A3": (297.0, 420.0),
    "A2": (420.0, 594.0),
    "A1": (594.0, 841.0),
    "20X30": (200.0, 300.0),
    "30X40": (300.0, 400.0),
    "40X50": (400.0, 500.0),
    "40X60": (400.0, 600.0),
    "50X70": (500.0, 700.0),
    "60X90": (600.0, 900.0),
}

CUSTOM_RATIO_MIN = 0.60
CUSTOM_RATIO_MAX = 0.80
# These bounds describe a practical physical print canvas, not a catalog of
# supported poster sizes. Typical 400–800 mm custom posters remain untouched;
# the lower bound leaves room for the fixed museum inset and readable type.
CUSTOM_MIN_DIMENSION_MM = 100.0
CUSTOM_MAX_DIMENSION_MM = 3000.0
A4_AREA_MM2 = PAPER_MM["A4"][0] * PAPER_MM["A4"][1]
A4_RATIO = PAPER_MM["A4"][0] / PAPER_MM["A4"][1]


@dataclass(frozen=True)
class PrintDimensions:
    """Resolved physical print dimensions in millimetres.

    All renderer geometry is derived from this object after config
    resolution. ``trim`` is the finished artwork area; ``document`` includes
    bleed on each edge.
    """

    paper_size: str
    size_mode: str
    trim_width_mm: float
    trim_height_mm: float
    document_width_mm: float
    document_height_mm: float
    bleed_mm: float

    @property
    def trim_area_mm2(self) -> float:
        return self.trim_width_mm * self.trim_height_mm

    @property
    def document_width_pt(self) -> float:
        return self.document_width_mm * 72.0 / 25.4

    @property
    def document_height_pt(self) -> float:
        return self.document_height_mm * 72.0 / 25.4

    @property
    def trim_width_pt(self) -> float:
        return self.trim_width_mm * 72.0 / 25.4

    @property
    def trim_height_pt(self) -> float:
        return self.trim_height_mm * 72.0 / 25.4

    def as_dict(self) -> dict[str, Any]:
        return {
            "paper_size": self.paper_size,
            "size_mode": self.size_mode,
            "dimension_source": self.size_mode,
            "width_mm": self.trim_width_mm,
            "height_mm": self.trim_height_mm,
            "trim_width_mm": self.trim_width_mm,
            "trim_height_mm": self.trim_height_mm,
            "document_width_mm": self.document_width_mm,
            "document_height_mm": self.document_height_mm,
            "bleed_mm": self.bleed_mm,
        }

# Stable, public astronomical identifiers for a restrained set of bright-star labels.
BRIGHT_STAR_NAMES = {
    32349: "Sirius",
    30438: "Canopus",
    69673: "Arcturus",
    91262: "Vega",
    24608: "Capella",
    24436: "Rigel",
    37279: "Procyon",
    27989: "Betelgeuse",
    7588: "Achernar",
    68702: "Hadar",
    97649: "Altair",
    60718: "Acrux",
    21421: "Aldebaran",
    80763: "Antares",
    65474: "Spica",
    37826: "Pollux",
    113368: "Fomalhaut",
    102098: "Deneb",
    49669: "Regulus",
    33579: "Adhara",
    36850: "Castor",
    25336: "Bellatrix",
    25428: "Elnath",
    26311: "Alnilam",
    62956: "Alioth",
    54061: "Dubhe",
    67301: "Alkaid",
    9884: "Hamal",
    3419: "Diphda",
    677: "Alpheratz",
}

PLANET_SPECS = {
    "Mercury": ["mercury"],
    "Venus": ["venus"],
    "Mars": ["mars", "mars barycenter"],
    "Jupiter": ["jupiter barycenter", "jupiter"],
    "Saturn": ["saturn barycenter", "saturn"],
}

@dataclass
class Event:
    date: str
    time: str
    place: str
    display_place: str
    latitude: float
    longitude: float
    timezone_name: str
    local_dt: datetime
    utc_dt: datetime
    time_precision: str
    geocoder_result: str | None
    fold: int = 0
    utc_offset: str = "+00:00"

def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out

def load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data or {}


def _normalise_style_preset(name: Any) -> str:
    """Validate and canonicalise the public style-preset enum."""
    value = str(name or "").strip().lower()
    if value not in STYLE_PRESET_NAMES:
        choices = ", ".join(STYLE_PRESET_NAMES)
        raise ValueError(f"style_preset must be one of {choices}; got {name!r}.")
    return value


def _normalise_title_position(value: Any) -> str:
    """Validate the opt-in title placement while preserving the old default."""
    position = str(value or "bottom").strip().lower()
    if position not in {"bottom", "top"}:
        raise ValueError(
            "visual.layout.title_position must be 'bottom' or 'top'."
        )
    return position


def _visual_style(source: dict[str, Any]) -> dict[str, Any]:
    """Extract only visual keys from a complete style source."""
    style = copy.deepcopy(source)
    for key in ("print", "display_metadata", "display", "metadata", "astronomy"):
        style.pop(key, None)
    return style


def resolve_style_preset(name: str) -> dict[str, Any]:
    """Return a fresh copy of one visual style preset's resolved defaults.

    ``archive`` is exactly the visual portion of ``assets/museum-style.yaml``.
    ``framed`` and ``minimal`` layer the approved sample overrides from
    ``assets/style-presets.yaml`` on that archive baseline.  The returned
    mapping is independent and may be edited by a caller without mutating a
    subsequent resolution.
    """
    preset = _normalise_style_preset(name)
    archive = _visual_style(load_yaml(STYLE_PATH))
    if preset == "archive":
        return archive

    preset_source = load_yaml(STYLE_PRESETS_PATH)
    overrides = preset_source.get(preset)
    if not isinstance(overrides, dict):
        raise ValueError(f"Style preset {preset!r} is not defined in {STYLE_PRESETS_PATH.name}.")
    return deep_merge(archive, copy.deepcopy(overrides))


def apply_style_preset(config: Mapping[str, Any], name: str) -> dict[str, Any]:
    """Return ``config`` with its visual layer reset to ``name``.

    Event, astronomy, display, print, output, data, and other request fields
    are copied unchanged.  Existing visual keys are intentionally discarded so
    a GUI style switch cannot carry stale overrides from the previously chosen
    preset; legacy ``poster`` visual keys are removed while its display and
    print keys remain available for compatibility.
    """
    preset = _normalise_style_preset(name)
    source_config = copy.deepcopy(dict(config))
    source_astronomy = source_config.get("astronomy")
    source_visual = source_config.get("visual")
    source_poster = source_config.get("poster")

    # Magnitude is an astronomy choice even though the legacy schema placed it
    # under poster/visual.  Carry an explicit choice across a style switch,
    # while ignoring the full resolved preset's ordinary 6.5 default.
    magnitude_limit: Any = None
    if isinstance(source_astronomy, dict) and "magnitude_limit" in source_astronomy:
        magnitude_limit = source_astronomy["magnitude_limit"]
    elif isinstance(source_poster, dict) and "magnitude_limit" in source_poster:
        magnitude_limit = source_poster["magnitude_limit"]
    elif isinstance(source_visual, dict):
        source_stars = source_visual.get("stars")
        if isinstance(source_stars, dict) and "magnitude_limit" in source_stars:
            old_preset = source_config.get("style_preset")
            old_default: Any = None
            if old_preset is not None:
                try:
                    old_default = resolve_style_preset(old_preset)["stars"].get("magnitude_limit")
                except (TypeError, ValueError, KeyError):
                    old_default = None
            if old_preset is None or source_stars["magnitude_limit"] != old_default:
                magnitude_limit = source_stars["magnitude_limit"]

    result = copy.deepcopy(dict(config))
    result["style_preset"] = preset
    result["visual"] = resolve_style_preset(preset)
    if magnitude_limit is not None:
        result.setdefault("astronomy", {})["magnitude_limit"] = magnitude_limit
    poster = result.get("poster")
    if isinstance(poster, dict):
        for key in (
            "constellation_lines",
            "constellation_labels",
            "bright_star_labels",
            "planet_labels",
            "show_moon",
            "show_sun",
            "magnitude_limit",
        ):
            poster.pop(key, None)
    return result


def _format_utc_offset(offset: Any) -> str:
    """Return a canonical ``+HH:MM``/``-HH:MM`` UTC offset string."""
    if offset is None:
        raise ValueError("UTC offset cannot be empty.")
    value = str(offset).strip()
    match = re.fullmatch(r"([+-])(\d{2}):(\d{2})", value)
    if not match:
        raise ValueError("event.utc_offset must use the form +HH:MM or -HH:MM.")
    hours, minutes = int(match.group(2)), int(match.group(3))
    if hours > 23 or minutes > 59:
        raise ValueError(f"Invalid UTC offset {value!r}.")
    sign = -1 if match.group(1) == "-" else 1
    total_minutes = sign * (hours * 60 + minutes)
    sign = "-" if total_minutes < 0 else "+"
    absolute = abs(total_minutes)
    return f"{sign}{absolute // 60:02d}:{absolute % 60:02d}"


def _offset_to_timedelta(value: str):
    sign = -1 if value.startswith("-") else 1
    hours, minutes = (int(part) for part in value[1:].split(":"))
    from datetime import timedelta

    return timedelta(minutes=sign * (hours * 60 + minutes))


def _timedelta_to_offset(delta: Any) -> str:
    if delta is None:
        return "unknown"
    total_seconds = int(delta.total_seconds())
    sign = "-" if total_seconds < 0 else "+"
    absolute = abs(total_seconds)
    hours, remainder = divmod(absolute, 3600)
    minutes, seconds = divmod(remainder, 60)
    suffix = f":{seconds:02d}" if seconds else ""
    return f"{sign}{hours:02d}:{minutes:02d}{suffix}"

def cache_dir_from_config(cfg: dict[str, Any]) -> Path:
    configured = (cfg.get("data") or {}).get("cache_directory")
    if configured:
        return Path(configured).expanduser().resolve()
    if platform.system() == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif platform.system() == "Darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "time-place-star-map"

def download_file(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "time-place-star-map/1.0 (+Codex skill)"},
    )
    with urllib.request.urlopen(req, timeout=90) as response, tmp.open("wb") as f:
        shutil.copyfileobj(response, f)
    tmp.replace(dest)
    return dest

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_png_dimensions(path: Path) -> tuple[int, int]:
    """Read the actual PNG IHDR dimensions without loading the raster."""
    with path.open("rb") as handle:
        header = handle.read(24)
    if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"Rendered preview is not a valid PNG: {path.name}")
    return struct.unpack(">II", header[16:24])

def resolve_location(event_cfg: dict[str, Any]) -> tuple[float, float, str | None]:
    lat = event_cfg.get("latitude")
    lon = event_cfg.get("longitude")
    resolved_coordinates = event_cfg.get("resolved_coordinates") or {}
    if lat is None:
        lat = resolved_coordinates.get("latitude_deg")
    if lon is None:
        lon = resolved_coordinates.get("longitude_deg")
    if lat is not None and lon is not None:
        return float(lat), float(lon), None

    place = str(event_cfg.get("place") or "").strip()
    if not place:
        raise ValueError("event.place is required when latitude/longitude are absent.")

    geocoder = Nominatim(user_agent="time-place-star-map-codex-skill")
    result = geocoder.geocode(place, exactly_one=True, timeout=15)
    if result is None:
        raise RuntimeError(
            f"Could not geocode {place!r}. Supply event.latitude/event.longitude explicitly."
        )
    return float(result.latitude), float(result.longitude), str(result.address)

def resolve_timezone(event_cfg: dict[str, Any], lat: float, lon: float) -> str:
    explicit = event_cfg.get("timezone")
    if explicit:
        try:
            ZoneInfo(str(explicit))
        except Exception as exc:
            raise ValueError(f"Invalid IANA timezone {explicit!r}: {exc}") from exc
        return str(explicit)

    tf = TimezoneFinder()
    name = tf.timezone_at(lat=lat, lng=lon)
    if not name:
        raise RuntimeError(
            "Could not resolve an IANA timezone from coordinates. "
            "Supply event.timezone explicitly."
        )
    return name

def parse_local_datetime(
    date_s: str,
    time_s: str,
    tz_name: str,
    fold: int | None = None,
    utc_offset: str | None = None,
) -> tuple[datetime, datetime]:
    """Resolve a local civil time without guessing through a clock change.

    ``zoneinfo`` deliberately exposes both sides of a fold, but defaults to
    fold=0.  That default is unsafe for an archival artwork, so an ambiguous
    time requires an explicit fold.  A supplied UTC offset is an additional
    consistency check, not a replacement for the IANA timezone.
    """
    try:
        d = datetime.strptime(date_s, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("event.date must be YYYY-MM-DD") from exc

    parsed_t = None
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            parsed_t = datetime.strptime(time_s, fmt).time()
            break
        except ValueError:
            pass
    if parsed_t is None:
        raise ValueError("event.time must be HH:MM or HH:MM:SS")

    try:
        tz = ZoneInfo(tz_name)
    except Exception as exc:
        raise ValueError(f"Invalid IANA timezone {tz_name!r}: {exc}") from exc
    naive = datetime.combine(d, parsed_t)

    if fold is not None:
        if isinstance(fold, bool) or fold not in (0, 1):
            raise ValueError("event.fold must be 0 or 1 when supplied.")
        fold = int(fold)
    expected_offset = _format_utc_offset(utc_offset) if utc_offset is not None else None

    dt0 = naive.replace(tzinfo=tz, fold=0)
    dt1 = naive.replace(tzinfo=tz, fold=1)

    # Detect ambiguous fold where both variants round-trip but have different offsets.
    def roundtrips(dt: datetime) -> bool:
        back = dt.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)
        return back == naive

    valid0, valid1 = roundtrips(dt0), roundtrips(dt1)
    ambiguous = valid0 and valid1 and dt0.utcoffset() != dt1.utcoffset()
    if ambiguous and fold is None:
        if expected_offset is None:
            raise ValueError(
                f"{naive} in {tz_name} is ambiguous because of a DST clock change. "
                "Provide event.fold: 0 or 1 (or an explicit UTC offset) before rendering."
            )
        matching_folds = [
            candidate_fold
            for candidate_fold, candidate in ((0, dt0), (1, dt1))
            if candidate.utcoffset() == _offset_to_timedelta(expected_offset)
        ]
        if len(matching_folds) != 1:
            raise ValueError(
                f"event.utc_offset={expected_offset} does not select either side of the "
                f"ambiguous time {naive} in {tz_name}."
            )
        fold = matching_folds[0]
    if not valid0 and not valid1:
        raise ValueError(
            f"{naive} in {tz_name} is a nonexistent civil time because of a clock change."
        )

    chosen_fold = fold if fold is not None else (0 if valid0 else 1)
    local_dt = dt0 if chosen_fold == 0 else dt1
    if (not valid0 and chosen_fold == 0) or (not valid1 and chosen_fold == 1):
        raise ValueError(
            f"event.fold={chosen_fold} does not describe a valid civil time for "
            f"{naive} in {tz_name}."
        )
    if expected_offset is not None:
        actual_delta = local_dt.utcoffset()
        if actual_delta is None or actual_delta != _offset_to_timedelta(expected_offset):
            raise ValueError(
                f"event.utc_offset={expected_offset} conflicts with IANA timezone "
                f"{tz_name} (actual offset {_timedelta_to_offset(actual_delta)})."
            )
    return local_dt, local_dt.astimezone(timezone.utc)

def resolve_event(cfg: dict[str, Any]) -> Event:
    ecfg = cfg.get("event") or {}
    date_s = str(ecfg.get("date") or "").strip()
    time_s = str(ecfg.get("time") or "").strip()
    place = str(ecfg.get("place") or "").strip()
    if not date_s or not time_s or not place:
        raise ValueError("event.date, event.time, and event.place are required.")

    lat, lon, geocoder_result = resolve_location(ecfg)
    tz_name = resolve_timezone(ecfg, lat, lon)
    local_dt, utc_dt = parse_local_datetime(
        date_s,
        time_s,
        tz_name,
        fold=ecfg.get("fold"),
        utc_offset=ecfg.get("utc_offset"),
    )

    display_place = str(ecfg.get("display_place") or place).strip()
    precision = str(ecfg.get("time_precision") or "exact").strip().lower()
    if precision not in {"exact", "approximate"}:
        raise ValueError("event.time_precision must be exact or approximate.")

    return Event(
        date=date_s,
        time=time_s,
        place=place,
        display_place=display_place,
        latitude=lat,
        longitude=lon,
        timezone_name=tz_name,
        local_dt=local_dt,
        utc_dt=utc_dt,
        time_precision=precision,
        geocoder_result=geocoder_result,
        fold=int(local_dt.fold),
        utc_offset=_timedelta_to_offset(local_dt.utcoffset()),
    )


def _legacy_overrides(poster: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Translate the original ``poster`` request shape into the new schema."""
    visual: dict[str, Any] = {}
    display: dict[str, Any] = {}
    print_cfg: dict[str, Any] = {}

    visual_bool_map = {
        "constellation_lines": ("constellations", "lines"),
        "constellation_labels": ("constellations", "labels"),
        "bright_star_labels": ("bright_star_labels", "enabled"),
        "planet_labels": ("planets", "labels"),
        "show_moon": ("planets", "show_moon"),
        "show_sun": ("planets", "show_sun"),
    }
    for old_key, (section, new_key) in visual_bool_map.items():
        if old_key in poster:
            visual.setdefault(section, {})[new_key] = poster[old_key]
    if "magnitude_limit" in poster:
        visual.setdefault("stars", {})["magnitude_limit"] = poster["magnitude_limit"]

    for key in (
        "title",
        "custom_message",
        "show_location",
        "show_date",
        "show_time",
        "show_coordinates",
        "show_timezone",
        "show_cardinal_directions",
        "show_legend",
    ):
        if key in poster:
            display[key] = poster[key]
    for key in (
        "paper_size", "size_mode", "width_mm", "height_mm", "orientation",
        "dpi", "bleed_mm", "crop_marks",
    ):
        if key in poster:
            print_cfg[key] = poster[key]
    return visual, display, print_cfg


def _normalise_data_config(data_cfg: dict[str, Any], debug: bool = False) -> dict[str, Any]:
    """Keep request data portable; absolute paths are debug-only metadata."""
    out: dict[str, Any] = {}
    for key, value in data_cfg.items():
        if key in {"cache_directory", "ephemeris_path"} and value:
            path = Path(str(value)).expanduser()
            out[key] = str(path.resolve()) if debug else path.name
        else:
            out[key] = value
    return out


def _finite_mm(value: Any, field_name: str) -> float:
    """Parse a positive physical dimension without silently coercing nonsense."""
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a positive number of millimetres.")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a positive number of millimetres.") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{field_name} must be a positive finite number of millimetres.")
    return number


def resolve_print_dimensions(print_cfg: dict[str, Any]) -> PrintDimensions:
    """Resolve preset or custom print dimensions into one physical contract.

    The public request API is ``print.paper_size`` with ``A4``/``A3``/``A2``/
    ``A1`` or ``custom``.  ``size_mode: custom`` is accepted as a small
    compatibility convenience when a caller omits ``paper_size``.  The
    returned object is the only source of trim/document dimensions used by
    rendering, layout and export.
    """
    requested_paper = str(print_cfg.get("paper_size") or "A2").strip().upper()
    requested_mode = str(print_cfg.get("size_mode") or "").strip().lower()
    if requested_mode == "custom":
        requested_paper = "CUSTOM"

    if requested_paper == "CUSTOM":
        trim_w = _finite_mm(print_cfg.get("width_mm"), "print.width_mm")
        trim_h = _finite_mm(print_cfg.get("height_mm"), "print.height_mm")
        if trim_w < CUSTOM_MIN_DIMENSION_MM or trim_h < CUSTOM_MIN_DIMENSION_MM:
            raise ValueError(
                "Custom print width_mm and height_mm must each be at least "
                f"{CUSTOM_MIN_DIMENSION_MM:g} mm for the fixed safe layout."
            )
        if trim_w > CUSTOM_MAX_DIMENSION_MM or trim_h > CUSTOM_MAX_DIMENSION_MM:
            raise ValueError(
                "Custom print width_mm and height_mm must each be at most "
                f"{CUSTOM_MAX_DIMENSION_MM:g} mm."
            )
        ratio = trim_w / trim_h
        if ratio < CUSTOM_RATIO_MIN or ratio > CUSTOM_RATIO_MAX:
            raise ValueError(
                "Unsupported custom portrait ratio "
                f"{ratio:.3f}; supported width_mm/height_mm is "
                f"{CUSTOM_RATIO_MIN:.2f}–{CUSTOM_RATIO_MAX:.2f}. "
                "Use a custom composition for more extreme proportions."
            )
        # Keep the request token's documented spelling in resolved output;
        # preset names remain canonicalised to A4/A3/A2/A1.
        paper = "custom"
        mode = "custom"
    else:
        if requested_paper not in PAPER_MM:
            raise ValueError(
                f"Unsupported paper_size {requested_paper!r}; choose one of "
                f"{sorted(PAPER_MM)} or 'custom'."
            )
        trim_w, trim_h = PAPER_MM[requested_paper]
        paper = requested_paper
        mode = "preset"

    orientation = str(print_cfg.get("orientation") or "portrait").strip().lower()
    if orientation != "portrait":
        raise ValueError("V1.2 supports portrait orientation only.")
    bleed = print_cfg.get("bleed_mm", 0)
    if isinstance(bleed, bool):
        raise ValueError("print.bleed_mm must be a non-negative number.")
    try:
        bleed = float(bleed)
    except (TypeError, ValueError) as exc:
        raise ValueError("print.bleed_mm must be a non-negative number.") from exc
    if not math.isfinite(bleed) or bleed < 0 or bleed >= min(trim_w, trim_h) / 2:
        raise ValueError("print.bleed_mm must be finite, non-negative and smaller than half the trim size.")

    return PrintDimensions(
        paper_size=paper,
        size_mode=mode,
        trim_width_mm=float(trim_w),
        trim_height_mm=float(trim_h),
        document_width_mm=float(trim_w + 2.0 * bleed),
        document_height_mm=float(trim_h + 2.0 * bleed),
        bleed_mm=float(bleed),
    )


def responsive_metrics(
    dimensions: PrintDimensions,
    style: dict[str, Any],
) -> dict[str, Any]:
    """Derive restrained, physical-size-aware metrics from trim dimensions.

    A4 is the visual baseline: every baseline factor below is exactly 1 at
    210 × 297 mm.  Only detail scale receives a capped, low-exponent increase;
    physical type/border/line minimums remain in points or millimetres.
    """
    trim_w = dimensions.trim_width_mm
    trim_h = dimensions.trim_height_mm
    short_ratio = min(trim_w, trim_h) / PAPER_MM["A4"][0]
    responsive_cfg = style.get("responsive") or {}
    detail_exponent = float(responsive_cfg.get("detail_scale_exponent", 0.20))
    if detail_exponent <= 0:
        raise ValueError("responsive.detail_scale_exponent must be positive.")
    raw_detail = short_ratio ** detail_exponent
    detail_min = float(responsive_cfg.get("detail_scale_min", 0.94))
    detail_max = float(responsive_cfg.get("detail_scale_max", 1.20))
    if detail_min <= 0 or detail_max < detail_min:
        raise ValueError("responsive detail scale bounds are invalid.")
    detail_scale = max(detail_min, min(detail_max, raw_detail))

    circle_cfg = style.get("sky") or {}
    base_circle = float(circle_cfg.get("diameter_page_width", 0.75))
    ratio_exponent = float(responsive_cfg.get("circle_ratio_exponent", 0.20))
    circle_min = float(responsive_cfg.get("circle_min_fraction", 0.72))
    circle_max = float(responsive_cfg.get("circle_max_fraction", 0.78))
    circle_fraction = base_circle * (dimensions.trim_width_mm / dimensions.trim_height_mm / A4_RATIO) ** ratio_exponent
    circle_fraction = max(circle_min, min(circle_max, circle_fraction))

    line_scale = max(1.0, min(1.08, detail_scale ** 0.40))
    marker_scale = max(1.0, min(1.08, detail_scale ** 0.60))
    star_area_scale = detail_scale

    base_constellation_limit = int((style.get("constellations") or {}).get("max_labels", 12))
    base_bright_limit = int((style.get("bright_star_labels") or {}).get("max_labels", 8))
    increment = min(
        int(responsive_cfg.get("label_increment_max", 2)),
        max(0, int((detail_scale - 1.0) / float(responsive_cfg.get("label_increment_step", 0.08)))),
    )
    label_limits = {
        "constellation": base_constellation_limit + increment,
        "bright_star": base_bright_limit + increment,
    }

    sky_diameter_mm = trim_w * circle_fraction
    # This check is intentionally repeated at resolution time so impossible
    # custom dimensions fail before any network astronomy work starts.
    inset_mm = float((style.get("border") or {}).get("inset_mm", 16.0))
    if sky_diameter_mm > trim_w - 2.0 * inset_mm:
        raise ValueError(
            "Responsive sky circle does not fit inside the trim-relative border/safe area. "
            "Choose a wider supported portrait size or reduce the border inset."
        )
    top_fraction = float(circle_cfg.get("top_fraction", 0.925))
    circle_top_mm = trim_h * top_fraction
    circle_bottom_mm = circle_top_mm - sky_diameter_mm
    if circle_top_mm > trim_h - inset_mm or circle_bottom_mm < inset_mm:
        raise ValueError(
            "Responsive sky circle would cross the trim-relative safe area. "
            "Choose a less extreme portrait size or adjust the layout settings."
        )

    return {
        "trim_width_mm": trim_w,
        "trim_height_mm": trim_h,
        "trim_area_mm2": dimensions.trim_area_mm2,
        "area_ratio_to_a4": dimensions.trim_area_mm2 / A4_AREA_MM2,
        "detail_scale_exponent": detail_exponent,
        "aspect_ratio": trim_w / trim_h,
        "a4_baseline": {"trim_width_mm": 210.0, "trim_height_mm": 297.0},
        "short_side_ratio_to_a4": short_ratio,
        "raw_detail_scale": raw_detail,
        "detail_scale": detail_scale,
        "star_area_scale": star_area_scale,
        "line_width_scale": line_scale,
        "object_marker_scale": marker_scale,
        "circle_diameter_page_width": circle_fraction,
        "circle_diameter_mm": sky_diameter_mm,
        "circle_top_mm": circle_top_mm,
        "circle_bottom_mm": circle_bottom_mm,
        "label_limits": label_limits,
    }


def resolve_config(cfg: dict[str, Any], event: Event | None = None) -> dict[str, Any]:
    """Resolve a selected visual preset and request overrides into one config.

    Existing ``poster`` requests remain accepted.  New requests may use
    ``visual``, ``display_metadata`` and ``print`` directly; in either case
    this function is the only place where defaults are selected.  New-style
    requests without ``style_preset`` use ``framed``.  A request that still
    supplies the legacy ``poster`` section uses ``archive`` for compatibility.
    """
    style_source = load_yaml(STYLE_PATH)
    style_print = style_source.pop("print", {}) or {}
    style_display = style_source.pop(
        "display_metadata", style_source.pop("display", style_source.pop("metadata", {}))
    ) or {}
    style_astronomy = style_source.pop("astronomy", {}) or {}

    requested_preset = cfg.get("style_preset")
    if requested_preset is None:
        requested_preset = (
            "archive"
            if "poster" in cfg and cfg.get("poster") is not None
            else DEFAULT_STYLE_PRESET
        )
    style_preset = _normalise_style_preset(requested_preset)

    poster = cfg.get("poster") or {}
    legacy_visual, legacy_display, legacy_print = _legacy_overrides(poster)
    visual = resolve_style_preset(style_preset)
    visual = deep_merge(visual, legacy_visual)
    visual = deep_merge(visual, cfg.get("visual") or {})
    layout_cfg = visual.get("layout")
    if isinstance(layout_cfg, dict) and "title_position" in layout_cfg:
        layout_cfg["title_position"] = _normalise_title_position(
            layout_cfg.get("title_position")
        )

    display = dict(style_display)
    display = deep_merge(display, legacy_display)
    display = deep_merge(display, cfg.get("display_metadata") or cfg.get("display") or {})

    print_cfg = dict(style_print)
    print_cfg = deep_merge(print_cfg, legacy_print)
    print_cfg = deep_merge(print_cfg, cfg.get("print") or {})

    astronomy = dict(style_astronomy)
    astronomy = deep_merge(astronomy, cfg.get("astronomy") or {})
    stars_cfg = visual.setdefault("stars", {})
    if "magnitude_limit" in astronomy:
        stars_cfg["magnitude_limit"] = astronomy["magnitude_limit"]
    astronomy["magnitude_limit"] = float(stars_cfg["magnitude_limit"])

    dimensions = resolve_print_dimensions(print_cfg)
    print_cfg["paper_size"] = dimensions.paper_size
    print_cfg["size_mode"] = dimensions.size_mode
    print_cfg["dimension_source"] = dimensions.size_mode
    print_cfg["width_mm"] = dimensions.trim_width_mm
    print_cfg["height_mm"] = dimensions.trim_height_mm
    print_cfg["trim_width_mm"] = dimensions.trim_width_mm
    print_cfg["trim_height_mm"] = dimensions.trim_height_mm
    print_cfg["document_width_mm"] = dimensions.document_width_mm
    print_cfg["document_height_mm"] = dimensions.document_height_mm
    print_cfg["bleed_mm"] = dimensions.bleed_mm
    print_cfg["orientation"] = "portrait"
    try:
        dpi = int(print_cfg["dpi"])
    except (TypeError, ValueError) as exc:
        raise ValueError("print.dpi must be a positive integer.") from exc
    if isinstance(print_cfg["dpi"], bool) or dpi <= 0:
        raise ValueError("print.dpi must be a positive integer.")
    print_cfg["dpi"] = dpi
    print_cfg["crop_marks"] = bool(print_cfg["crop_marks"])
    print_cfg["responsive_metrics"] = responsive_metrics(dimensions, visual)

    if event is None:
        event = resolve_event(cfg)
    data_cfg = _normalise_data_config(cfg.get("data") or {}, bool((cfg.get("debug") or {}).get("paths")))
    out_cfg = cfg.get("output") or {}
    output_directory = str(out_cfg.get("directory") or "./output")
    output_record = {
        "directory": output_directory if bool((cfg.get("debug") or {}).get("paths")) else Path(output_directory).name,
        "files": {
            "svg": "star-map.svg",
            "pdf": "star-map-print.pdf",
            "png": "star-map-preview.png",
            "metadata": "metadata.json",
            "accuracy": "accuracy.txt",
            "resolved_config": "resolved-config.yaml",
        },
    }

    event_record = {
        "date": event.date,
        "time": event.time,
        "place": event.place,
        "display_place": event.display_place,
        "resolved_coordinates": {
            "latitude_deg": event.latitude,
            "longitude_deg": event.longitude,
        },
        "timezone": event.timezone_name,
        "local_time": event.local_dt.isoformat(),
        "utc_time": event.utc_dt.isoformat(),
        "fold": event.fold,
        "utc_offset": event.utc_offset,
        "time_precision": event.time_precision,
    }
    return {
        "schema_version": SCHEMA_VERSION,
        "style_preset": style_preset,
        "event": event_record,
        "display_metadata": display,
        "astronomy": astronomy,
        "visual": visual,
        "print": print_cfg,
        "data": data_cfg,
        "output": output_record,
    }

def choose_ephemeris(cfg: dict[str, Any], event: Event, loader: Loader) -> tuple[Any, Path, str]:
    override = (cfg.get("data") or {}).get("ephemeris_path")
    if override:
        path = Path(str(override)).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"Configured ephemeris_path does not exist: {path}")
        return load_file(str(path)), path, path.name

    year = event.utc_dt.year
    if 1849 <= year <= 2150:
        name = "de440s.bsp"
    elif 1550 <= year <= 2650:
        name = "de440.bsp"
    else:
        raise RuntimeError(
            "This V1 package does not auto-download a multi-gigabyte long-range ephemeris "
            f"for year {year}. Supply data.ephemeris_path pointing to a compatible JPL BSP."
        )

    eph = loader(name)
    path = loader.path_to(name)
    return eph, Path(path), name

def load_constellation_data(cache_dir: Path) -> tuple[dict[str, Any], Path]:
    path = cache_dir / "stellarium" / f"western-{STELLARIUM_COMMIT}.json"
    download_file(STELLARIUM_CONSTELLATIONS_URL, path)
    return json.loads(path.read_text(encoding="utf-8")), path

def sky_project(alt_deg: np.ndarray, az_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    r = (90.0 - np.asarray(alt_deg, dtype=float)) / 90.0
    az = np.deg2rad(np.asarray(az_deg, dtype=float))
    x = -r * np.sin(az)
    y = r * np.cos(az)
    return x, y, r

def body_from_candidates(eph: Any, candidates: list[str]) -> Any | None:
    for name in candidates:
        try:
            return eph[name]
        except Exception:
            continue
    return None

def font_candidates(cjk: bool) -> list[str]:
    if cjk:
        return [
            "PingFang SC",
            "Hiragino Sans GB",
            "Hiragino Sans",
            "Source Han Sans SC",
            "Noto Sans CJK SC",
            "Noto Sans CJK JP",
            "Noto Sans CJK KR",
            "Microsoft YaHei",
            "SimHei",
            "Arial Unicode MS",
            "DejaVu Sans",
        ]
    return [
        "Helvetica Neue",
        "Helvetica",
        "Avenir Next",
        "Avenir",
        "Inter",
        "Arial",
        "DejaVu Sans",
    ]

def contains_cjk(text: str) -> bool:
    # Include the scripts most often missed by a Han-only heuristic.
    ranges = (
        (0x2E80, 0x2FFF),   # CJK radicals and punctuation
        (0x1100, 0x11FF),   # Hangul Jamo
        (0x3040, 0x30FF),   # Hiragana/Katakana
        (0x3130, 0x318F),   # Hangul compatibility Jamo
        (0x31F0, 0x31FF),   # Katakana extensions
        (0x3400, 0x4DBF),   # CJK extension A
        (0x4E00, 0x9FFF),   # CJK unified ideographs
        (0xAC00, 0xD7AF),   # Hangul syllables
        (0xF900, 0xFAFF),   # CJK compatibility ideographs
        (0xFF65, 0xFF9F),   # half-width Katakana
    )
    return any(any(start <= ord(ch) <= end for start, end in ranges) for ch in text)


class FontCoverageError(ValueError):
    """Raised when no installed font contains every requested glyph."""


@lru_cache(maxsize=256)
def _font_cmap(path: str) -> frozenset[int]:
    """Read all Unicode cmap tables, including every face in a TTC."""
    suffix = Path(path).suffix.lower()
    fonts = []
    if suffix in {".ttc", ".otc"}:
        fonts = list(TTCollection(path, lazy=True).fonts)
    else:
        fonts = [TTFont(path, lazy=True)]
    codepoints: set[int] = set()
    try:
        for font in fonts:
            for table in font["cmap"].tables:
                codepoints.update(int(cp) for cp in table.cmap)
    finally:
        for font in fonts:
            try:
                font.close()
            except Exception:
                pass
    return frozenset(codepoints)


def font_missing_codepoints(font_path: str | Path, text: str) -> list[int]:
    """Return non-whitespace code points absent from a font's cmap."""
    try:
        cmap = _font_cmap(str(font_path))
    except Exception:
        return sorted({ord(ch) for ch in text if not ch.isspace()})
    return sorted({ord(ch) for ch in text if not ch.isspace() and ord(ch) not in cmap})


def font_supports_text(font_path: str | Path, text: str) -> bool:
    return not font_missing_codepoints(font_path, text)

def choose_font(text: str) -> str:
    entries = list(font_manager.fontManager.ttflist)
    preferred = font_candidates(contains_cjk(text))
    ordered: list[Any] = []
    seen: set[str] = set()
    for candidate in preferred:
        for entry in entries:
            if entry.name == candidate and str(entry.fname) not in seen:
                ordered.append(entry)
                seen.add(str(entry.fname))
    # A user may have installed a suitable font under a different family name.
    for entry in sorted(entries, key=lambda e: (str(e.name), str(e.fname))):
        if str(entry.fname) not in seen:
            ordered.append(entry)
            seen.add(str(entry.fname))
    missing: set[int] = set()
    for entry in ordered:
        absent = font_missing_codepoints(entry.fname, text)
        if not absent:
            return entry.name
        missing.update(absent)
    printable = ", ".join(f"U+{cp:04X}" for cp in sorted(missing)[:12])
    if len(missing) > 12:
        printable += ", …"
    raise FontCoverageError(
        "No installed font covers all artwork text. "
        f"Missing glyphs: {printable or 'unknown'}. Install a compatible local font "
        "without bundling it in the Skill."
    )


DEFAULT_TYPOGRAPHY = dict(load_yaml(STYLE_PATH)["typography"])


def _trim_area_from_value(
    paper: str | PrintDimensions | dict[str, Any] | tuple[float, float],
    *,
    trim_width_mm: float | None = None,
    trim_height_mm: float | None = None,
) -> tuple[float, float]:
    if trim_width_mm is not None or trim_height_mm is not None:
        if trim_width_mm is None or trim_height_mm is None:
            raise ValueError("Both trim_width_mm and trim_height_mm are required together.")
        return _finite_mm(trim_width_mm, "trim_width_mm"), _finite_mm(trim_height_mm, "trim_height_mm")
    if isinstance(paper, PrintDimensions):
        return paper.trim_width_mm, paper.trim_height_mm
    if isinstance(paper, dict):
        width = paper.get("trim_width_mm", paper.get("width_mm"))
        height = paper.get("trim_height_mm", paper.get("height_mm"))
        return _finite_mm(width, "trim_width_mm"), _finite_mm(height, "trim_height_mm")
    if isinstance(paper, (tuple, list)) and len(paper) == 2:
        return _finite_mm(paper[0], "trim_width_mm"), _finite_mm(paper[1], "trim_height_mm")
    paper_name = str(paper).upper()
    if paper_name not in PAPER_MM:
        raise ValueError(
            f"Unsupported paper size {paper!r}; pass resolved custom dimensions for custom paper."
        )
    return PAPER_MM[paper_name]


def scale_pt(
    base_a2: float,
    paper: str | PrintDimensions | dict[str, Any] | tuple[float, float],
    role: str | None = None,
    typography: dict[str, Any] | None = None,
    *,
    trim_width_mm: float | None = None,
    trim_height_mm: float | None = None,
) -> float:
    """Scale a physical point size using fourth-root trim-area scaling.

    ``paper`` remains string-compatible for v1.1 callers, while new custom
    requests pass the resolved ``PrintDimensions`` object (or explicit trim
    dimensions).  The A4 result is unchanged and role clamps remain explicit.
    """
    w, h = _trim_area_from_value(
        paper, trim_width_mm=trim_width_mm, trim_height_mm=trim_height_mm
    )
    aw, ah = PAPER_MM["A2"]
    exponent = float((typography or {}).get("scale_exponent", 0.25))
    size = float(base_a2) * ((w * h) / (aw * ah)) ** exponent
    if role:
        spec = typography or {}
        minimum = spec.get(f"{role}_min_pt", DEFAULT_TYPOGRAPHY.get(f"{role}_min_pt"))
        maximum = spec.get(f"{role}_max_pt", DEFAULT_TYPOGRAPHY.get(f"{role}_max_pt"))
        if minimum is not None:
            size = max(size, float(minimum))
        if maximum is not None:
            size = min(size, float(maximum))
    return size


def typography_sizes(
    paper: str | PrintDimensions | dict[str, Any] | tuple[float, float],
    style: dict[str, Any],
) -> dict[str, float]:
    spec = dict(DEFAULT_TYPOGRAPHY)
    spec.update(style.get("typography") or {})
    return {
        "title": scale_pt(float(spec["title_pt_a2"]), paper, "title", spec),
        "metadata": scale_pt(float(spec["metadata_pt_a2"]), paper, "metadata", spec),
        "message": scale_pt(float(spec["message_pt_a2"]), paper, "message", spec),
        "label": scale_pt(float(spec["label_pt_a2"]), paper, "label", spec),
    }

def magnitude_sizes(
    mags: np.ndarray,
    style: dict[str, Any],
    detail_scale: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    scfg = style["stars"]
    mlim = float(scfg["magnitude_limit"])
    # Areas receive only a low, capped responsive adjustment.  Alpha remains
    # the A4 museum baseline so larger paper does not become theatrically bright.
    area_cap = float((style.get("responsive") or {}).get("detail_scale_max", 1.20))
    area_scale = max(1.0, min(area_cap, float(detail_scale)))
    min_s = float(scfg["min_size_pt2"]) * area_scale
    max_s = float(scfg["max_size_pt2"]) * area_scale
    mags = np.asarray(mags, dtype=float)
    # Perceptual non-linear mapping: bright stars get strong anchors without giant discs.
    t = np.clip((mlim - mags) / (mlim + 1.6), 0.0, 1.0)
    sizes = min_s + (max_s - min_s) * np.power(t, 2.15)
    faint_a = float(scfg["faint_alpha"])
    bright_a = float(scfg["bright_alpha"])
    alpha = faint_a + (bright_a - faint_a) * np.power(t, 0.8)
    return sizes, alpha

def format_date(event: Event) -> str:
    return event.local_dt.strftime("%d %B %Y")

def format_time(event: Event) -> str:
    return event.local_dt.strftime("%H:%M")

def safe_star_dataframe(loader: Loader) -> tuple[pd.DataFrame, Path]:
    with loader.open(hipparcos.URL) as f:
        df = hipparcos.load_dataframe(f)
    # Skyfield caches the basename from the URL.
    path = Path(loader.path_to(Path(hipparcos.URL).name))
    df = df.dropna(subset=["ra_degrees", "dec_degrees", "magnitude"])
    return df, path

def visible_constellation_candidates(
    constellation_data: dict[str, Any],
    coord_by_hip: dict[int, tuple[float, float, float]],
) -> list[dict[str, Any]]:
    candidates = []
    for con in constellation_data.get("constellations", []):
        hips = []
        for poly in con.get("lines", []):
            hips.extend(hip_ids_from_poly(poly))
        uniq = list(dict.fromkeys(hips))
        pts = [coord_by_hip[h] for h in uniq if h in coord_by_hip and coord_by_hip[h][2] >= 0]
        if len(pts) < 2:
            continue
        xs = np.array([p[0] for p in pts])
        ys = np.array([p[1] for p in pts])
        cx, cy = float(np.median(xs)), float(np.median(ys))
        centrality = 1.0 - min(1.0, math.hypot(cx, cy))
        score = len(pts) + 3.0 * centrality
        common = con.get("common_name") or {}
        label = common.get("native") or common.get("english") or con.get("iau")
        if not label:
            continue
        candidates.append({"label": str(label), "x": cx, "y": cy, "score": score})
    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates

def hip_ids_from_poly(poly: list[Any]) -> list[int]:
    """Extract Hipparcos IDs while ignoring Stellarium line-style markers."""
    ids = []
    for value in poly:
        try:
            ids.append(int(value))
        except (TypeError, ValueError):
            continue
    return ids

def spaced_labels(candidates: list[dict[str, Any]], max_count: int, min_dist: float) -> list[dict[str, Any]]:
    selected = []
    for c in candidates:
        if math.hypot(c["x"], c["y"]) > 0.92:
            continue
        if all(math.hypot(c["x"] - s["x"], c["y"] - s["y"]) >= min_dist for s in selected):
            selected.append(c)
        if len(selected) >= max_count:
            break
    return selected


def bbox_overlaps(a: Bbox, b: Bbox, padding: float = 0.0) -> bool:
    """Return whether two display-space text/anchor boxes overlap."""
    if padding:
        a = a.expanded((a.width + 2 * padding) / max(a.width, 1), (a.height + 2 * padding) / max(a.height, 1))
        b = b.expanded((b.width + 2 * padding) / max(b.width, 1), (b.height + 2 * padding) / max(b.height, 1))
    return a.overlaps(b)


class LabelCollisionManager:
    """Place labels by rendered bounding boxes while keeping anchors fixed."""

    def __init__(self, ax: Any, fig: Any):
        self.ax = ax
        self.fig = fig
        self.renderer = None
        self.entries: list[dict[str, Any]] = []
        self.anchors: list[dict[str, Any]] = []

    def refresh(self) -> None:
        self.fig.canvas.draw()
        self.renderer = self.fig.canvas.get_renderer()

    def reserve_anchor(self, key: str, x: float, y: float, radius_px: float = 4.0, priority: int = 100) -> None:
        self.refresh()
        cx, cy = self.ax.transData.transform((x, y))
        self.anchors.append({
            "key": key,
            "priority": priority,
            "bbox": Bbox.from_bounds(cx - radius_px, cy - radius_px, 2 * radius_px, 2 * radius_px),
        })

    def _within_axes(self, bbox: Bbox) -> bool:
        # Avoid clipping text at the map edge.  The axes is intentionally a
        # little larger than the horizon, so this still permits small offsets.
        bounds = self.ax.bbox
        return (
            bbox.x0 >= bounds.x0 - 2
            and bbox.x1 <= bounds.x1 + 2
            and bbox.y0 >= bounds.y0 - 2
            and bbox.y1 <= bounds.y1 + 2
        )

    def place(
        self,
        text: str,
        x: float,
        y: float,
        *,
        anchor_key: str,
        priority: int,
        fontsize: float,
        fontfamily: str,
        color: str,
        alpha: float,
        offsets: list[tuple[float, float]],
        ha: str = "left",
        va: str = "bottom",
    ) -> bool:
        for dx, dy in offsets:
            artist = self.ax.annotate(
                text,
                (x, y),
                xytext=(dx, dy),
                textcoords="offset points",
                ha=ha,
                va=va,
                fontsize=fontsize,
                fontfamily=fontfamily,
                color=color,
                alpha=alpha,
                zorder=12,
                annotation_clip=False,
            )
            self.refresh()
            bbox = artist.get_window_extent(self.renderer)
            if not self._within_axes(bbox):
                artist.remove()
                continue
            conflicts = []
            for entry in self.entries:
                if bbox_overlaps(bbox, entry["bbox"], padding=1.5):
                    conflicts.append(entry)
            for anchor in self.anchors:
                if anchor["key"] != anchor_key and bbox_overlaps(bbox, anchor["bbox"], padding=1.5):
                    conflicts.append(anchor)
            if any(entry.get("priority", 100) >= priority for entry in conflicts):
                artist.remove()
                continue
            for entry in conflicts:
                old_artist = entry.get("artist")
                if old_artist is not None:
                    old_artist.remove()
                if entry in self.entries:
                    self.entries.remove(entry)
            self.entries.append({
                "artist": artist,
                "bbox": bbox,
                "priority": priority,
                "key": anchor_key,
            })
            return True
        return False

    def overlap_count(self) -> int:
        """Count any remaining text-box intersections (a render invariant)."""
        count = 0
        for index, first in enumerate(self.entries):
            for second in self.entries[index + 1 :]:
                if bbox_overlaps(first["bbox"], second["bbox"]):
                    count += 1
        return count


def _text_width_px(fig: Any, text: str, fontfamily: str, fontsize: float) -> float:
    renderer = fig.canvas.get_renderer()
    artist = Text(0, 0, text, fontproperties=FontProperties(family=fontfamily, size=fontsize))
    artist.set_figure(fig)
    return float(artist.get_window_extent(renderer).width)


def wrap_text_by_width(
    text: str,
    *,
    fig: Any,
    fontfamily: str,
    fontsize: float,
    max_width_px: float,
) -> list[str]:
    """Wrap without changing characters; line breaks are layout-only."""
    fig.canvas.draw()
    lines: list[str] = []
    for original in str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if original == "":
            lines.append("")
            continue
        remaining = original
        while remaining:
            if _text_width_px(fig, remaining, fontfamily, fontsize) <= max_width_px:
                lines.append(remaining)
                break
            # Find the longest fitting prefix in logarithmic time.  Measuring
            # text through a real renderer is comparatively expensive, so do
            # not walk every character for a long message.
            low, high, cut = 1, len(remaining), 1
            while low <= high:
                middle = (low + high) // 2
                if _text_width_px(fig, remaining[:middle], fontfamily, fontsize) <= max_width_px:
                    cut = middle
                    low = middle + 1
                else:
                    high = middle - 1
            # Prefer a whitespace boundary for Latin text, but retain all
            # source characters (including the whitespace) in the output.
            boundary = max(remaining.rfind(" ", 1, cut + 1), remaining.rfind("\t", 1, cut + 1))
            if boundary > 0:
                cut = boundary + 1
            lines.append(remaining[:cut])
            remaining = remaining[cut:]
    return lines or [""]


def measure_text_block(
    fig: Any,
    text: str,
    *,
    fontfamily: str,
    fontsize: float,
    linespacing: float = 1.2,
) -> tuple[float, float]:
    renderer = fig.canvas.get_renderer()
    artist = Text(
        0,
        0,
        text,
        fontproperties=FontProperties(family=fontfamily, size=fontsize),
        linespacing=linespacing,
    )
    artist.set_figure(fig)
    box = artist.get_window_extent(renderer)
    return float(box.width), float(box.height)


def resolve_top_title_layout(
    fig: Any,
    *,
    title: str,
    page_font: str,
    title_size: float,
    circle_top: float,
    circle_bottom: float,
    trim_height_mm: float,
    trim_bottom_fraction: float,
    safe_inset_mm: float,
    style: dict[str, Any],
    document_height_mm: float | None = None,
) -> dict[str, Any]:
    """Measure a top title and make the smallest safe sky translation.

    The sky's diameter and all projected astronomy remain unchanged.  The
    returned ``circle_top``/``circle_bottom`` coordinates move the existing
    axes down only when the measured title and its physical gap would touch
    the circle.  Coordinates are figure fractions so they can be applied to
    an already-created Matplotlib axes without changing any astronomical
    positions.
    """
    if not str(title).strip():
        raise ValueError("A top title layout requires non-empty title text.")
    document_height = float(document_height_mm or trim_height_mm)
    if document_height <= 0:
        raise ValueError("document_height_mm must be positive for top-title layout.")
    layout_cfg = style.get("layout") or {}
    try:
        title_offset_mm = float(layout_cfg.get("top_title_offset_mm", 34.0))
        circle_gap_mm = float(layout_cfg.get("top_title_circle_gap_mm", 7.0))
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "layout.top_title_offset_mm and top_title_circle_gap_mm must be numbers."
        ) from exc
    if not math.isfinite(title_offset_mm) or title_offset_mm <= 0:
        raise ValueError("layout.top_title_offset_mm must be a positive number.")
    if not math.isfinite(circle_gap_mm) or circle_gap_mm < 0:
        raise ValueError("layout.top_title_circle_gap_mm must be non-negative.")

    fig.canvas.draw()
    width_px, height_px = measure_text_block(
        fig,
        str(title),
        fontfamily=page_font,
        fontsize=title_size,
        linespacing=1.1,
    )
    title_height_fraction = height_px / fig.bbox.height
    title_half_fraction = title_height_fraction / 2.0
    trim_top = trim_bottom_fraction + trim_height_mm / document_height
    safe_top = trim_top - safe_inset_mm / document_height
    center = trim_top - title_offset_mm / document_height
    # Keep the measured title inside the trim-relative border safe area.  If
    # a caller chooses a tighter custom offset, lowering the centre is the
    # smallest adjustment that preserves the title's requested placement.
    center = min(center, safe_top - title_half_fraction)
    title_top = center + title_half_fraction
    title_bottom = center - title_half_fraction
    safe_bottom = trim_bottom_fraction + safe_inset_mm / document_height
    if title_bottom <= safe_bottom:
        raise ValueError(
            "Top title is too tall for the trim-relative safe area; choose a larger paper or shorter title."
        )

    required_circle_top = title_bottom - circle_gap_mm / document_height
    sky_shift_fraction = max(0.0, circle_top - required_circle_top)
    final_circle_top = circle_top - sky_shift_fraction
    final_circle_bottom = circle_bottom - sky_shift_fraction
    if final_circle_bottom < safe_bottom:
        raise ValueError(
            "Top title leaves no trim-relative safe area below the sky circle; choose a larger paper or adjust layout."
        )
    if title_bottom - final_circle_top + 1e-12 < circle_gap_mm / document_height:
        raise ValueError("Top title and sky circle overlap after layout measurement.")

    def trim_mm_from_figure_y(value: float) -> float:
        return (value - trim_bottom_fraction) * document_height

    return {
        "position": "top",
        "center": center,
        "top": title_top,
        "bottom": title_bottom,
        "height_fraction": title_height_fraction,
        "height_mm": title_height_fraction * document_height,
        "width_px": width_px,
        "offset_from_trim_top_mm": (trim_top - center) * document_height,
        "circle_gap_mm": circle_gap_mm,
        "sky_shift_mm": sky_shift_fraction * document_height,
        "circle_top": final_circle_top,
        "circle_bottom": final_circle_bottom,
        "circle_top_mm": trim_mm_from_figure_y(final_circle_top),
        "circle_bottom_mm": trim_mm_from_figure_y(final_circle_bottom),
    }


def build_vertical_layout(
    fig: Any,
    *,
    title: str | None,
    message: str | None,
    metadata_lines: list[str],
    page_font: str,
    sizes: dict[str, float],
    circle_bottom: float,
    trim_height_mm: float,
    trim_bottom_fraction: float,
    safe_inset_mm: float,
    style: dict[str, Any],
    document_height_mm: float | None = None,
    content_width_px: float | None = None,
    title_position: str | None = None,
    title_layout: Mapping[str, Any] | None = None,
    circle_top: float | None = None,
) -> dict[str, Any]:
    """Compute a measured lower-page stack and reject genuine overflow."""
    fig.canvas.draw()
    if title is not None and not str(title).strip():
        title = None
    document_height = float(document_height_mm or trim_height_mm)
    layout_cfg = style.get("layout") or {}
    position_mode = _normalise_title_position(
        title_position if title_position is not None else layout_cfg.get("title_position")
    )
    if position_mode == "top" and title:
        if title_layout is None:
            if circle_top is None:
                raise ValueError("Top title layout requires the measured sky circle top.")
            title_layout = resolve_top_title_layout(
                fig,
                title=str(title),
                page_font=page_font,
                title_size=sizes["title"],
                circle_top=float(circle_top),
                circle_bottom=float(circle_bottom),
                trim_height_mm=trim_height_mm,
                trim_bottom_fraction=trim_bottom_fraction,
                safe_inset_mm=safe_inset_mm,
                style=style,
                document_height_mm=document_height,
            )
        # A direct caller may ask this function to measure the top title
        # itself.  Keep the lower typography region in sync with the shifted
        # circle just as the full renderer does after moving the axes.
        circle_top = float(title_layout["circle_top"])
        circle_bottom = float(title_layout.get("circle_bottom", circle_bottom))
        gap_fraction = float(title_layout.get("circle_gap_mm", 0.0)) / document_height
        if float(title_layout["bottom"]) - float(circle_top) + 1e-12 < gap_fraction:
            raise ValueError("Top title and sky circle overlap in the measured layout.")

    title_width_px: float | None = None
    if title:
        if title_layout is not None and "width_px" in title_layout:
            title_width_px = float(title_layout["width_px"])
        else:
            title_width_px, _ = measure_text_block(
                fig,
                str(title),
                fontfamily=page_font,
                fontsize=sizes["title"],
                linespacing=1.1,
            )
        if content_width_px is not None:
            max_title_width = content_width_px * float(
                layout_cfg.get("max_message_width_fraction", 0.78)
            )
            if title_width_px > max_title_width:
                raise ValueError(
                    "Title is wider than the safe typography area; shorten it or choose a larger paper."
                )
    gap_to_circle = float(layout_cfg.get("circle_to_text_gap_mm", 10.0)) / document_height
    section_gap = float(layout_cfg.get("section_gap_mm", 5.0)) / document_height
    safe_extra = float(layout_cfg.get("safe_bottom_extra_mm", 8.0)) / document_height
    lower_top = circle_bottom - gap_to_circle
    raw_safe_bottom = trim_bottom_fraction + ((safe_inset_mm / document_height) + safe_extra)
    # The v1.1 stack was centred across the entire lower half.  That keeps A4
    # exactly as-is, but makes the physical gap grow too much on A2/A1.  Keep
    # a bounded lower typography region whose height grows gently with paper
    # height, then centre the measured stack inside it.
    a4_sky = style.get("sky") or {}
    a4_layout_top = (
        float(a4_sky.get("top_fraction", 0.925))
        - float(a4_sky.get("diameter_page_width", 0.75))
        * PAPER_MM["A4"][0]
        / PAPER_MM["A4"][1]
        - float(layout_cfg.get("circle_to_text_gap_mm", 10.0)) / PAPER_MM["A4"][1]
    )
    a4_safe = (
        float(safe_inset_mm) + float(layout_cfg.get("safe_bottom_extra_mm", 8.0))
    ) / PAPER_MM["A4"][1]
    a4_region_mm = max(1.0, (a4_layout_top - a4_safe) * PAPER_MM["A4"][1])
    region_exponent = float(layout_cfg.get("responsive_region_exponent", 0.50))
    if region_exponent <= 0:
        raise ValueError("layout.responsive_region_exponent must be positive.")
    target_region_mm = a4_region_mm * (float(trim_height_mm) / PAPER_MM["A4"][1]) ** region_exponent
    target_safe_bottom = lower_top - target_region_mm / document_height
    safe_bottom = max(raw_safe_bottom, target_safe_bottom)
    if lower_top <= safe_bottom:
        raise ValueError("Configured sky circle leaves no safe vertical typography area.")

    typography: list[dict[str, Any]] = []
    message_lines: list[str] = []
    if message:
        max_fraction = float(layout_cfg.get("max_message_width_fraction", 0.78))
        max_width_px = (content_width_px or fig.bbox.width) * max_fraction
        message_lines = wrap_text_by_width(
            message,
            fig=fig,
            fontfamily=page_font,
            fontsize=sizes["message"],
            max_width_px=max_width_px,
        )
        max_lines = int(layout_cfg.get("max_message_lines", 10))
        if len(message_lines) > max_lines:
            warnings.warn(
                f"Custom message wraps to {len(message_lines)} lines; typography area may be too dense.",
                UserWarning,
            )
        message_text = "\n".join(message_lines)
        _, height = measure_text_block(
            fig,
            message_text,
            fontfamily=page_font,
            fontsize=sizes["message"],
            linespacing=float(layout_cfg.get("message_linespacing", 1.45)),
        )
        typography.append({"name": "message", "text": message_text, "height_px": height})

    if title and position_mode == "bottom":
        title = str(title)
        _, height = measure_text_block(
            fig, title, fontfamily=page_font, fontsize=sizes["title"], linespacing=1.1
        )
        typography.append({"name": "title", "text": title, "height_px": height})

    if metadata_lines:
        metadata_text = "\n".join(metadata_lines)
        _, height = measure_text_block(
            fig,
            metadata_text,
            fontfamily=page_font,
            fontsize=sizes["metadata"],
            linespacing=float(layout_cfg.get("metadata_linespacing", 1.35)),
        )
        typography.append({"name": "metadata", "text": metadata_text, "height_px": height})

    gap_count = max(0, len(typography) - 1)
    total_px = sum(section["height_px"] for section in typography)
    total_px += gap_count * section_gap * fig.bbox.height
    total_fraction = total_px / fig.bbox.height
    available = lower_top - safe_bottom
    if total_fraction > available:
        raise ValueError(
            "Custom text and metadata do not fit the target paper's safe area "
            f"({len(message_lines)} message lines, {total_fraction:.3f} available {available:.3f}). "
            "Shorten the custom message or choose a larger paper; the text was not rewritten."
        )

    center = (safe_bottom + lower_top) / 2.0
    top = center + total_fraction / 2.0
    positions: dict[str, float] = {}
    for section in typography:
        section_fraction = section["height_px"] / fig.bbox.height
        positions[section["name"]] = top - section_fraction / 2.0
        top -= section_fraction + section_gap
    if title and position_mode == "top" and title_layout is not None:
        positions["title"] = float(title_layout["center"])

    result = {
        "message_lines": message_lines,
        "positions": positions,
        "safe_bottom": safe_bottom,
        "top": lower_top,
        "height_fraction": total_fraction,
        "title_position": position_mode,
    }
    if title and position_mode == "top" and title_layout is not None:
        result["title_bounds"] = {
            "top": float(title_layout["top"]),
            "bottom": float(title_layout["bottom"]),
            "height_fraction": float(title_layout["height_fraction"]),
            "height_mm": float(title_layout["height_mm"]),
            "offset_from_trim_top_mm": float(title_layout["offset_from_trim_top_mm"]),
            "circle_gap_mm": float(title_layout["circle_gap_mm"]),
            "sky_shift_mm": float(title_layout["sky_shift_mm"]),
        }
    return result

def _twilight_state(sun_altitude_deg: float | None) -> str:
    if sun_altitude_deg is None:
        return "unknown"
    if sun_altitude_deg >= 0:
        return "day"
    if sun_altitude_deg >= -6:
        return "civil_twilight"
    if sun_altitude_deg >= -12:
        return "nautical_twilight"
    if sun_altitude_deg >= -18:
        return "astronomical_twilight"
    return "night"


def _source_record(
    *,
    filename: str,
    source_id: str,
    version: str,
    sha256: str | None,
    path: Path | None = None,
    debug: bool = False,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "filename": filename,
        "version": version,
        "sha256": sha256,
        "source_id": source_id,
    }
    if debug and path is not None:
        record["path"] = str(path)
    return record


def apply_pdf_boxes(pdf_path: Path, dimensions: PrintDimensions) -> dict[str, list[float]]:
    """Write explicit MediaBox/TrimBox values to the vector print PDF.

    Matplotlib owns the vector artwork and initial document MediaBox.  pypdf
    then adds the trim semantics required by print workflows without
    rasterising or changing the page geometry.  Coordinates are PDF points
    from the document's lower-left corner.
    """
    if PdfReader is None or PdfWriter is None or RectangleObject is None:
        raise RuntimeError(
            "PDF TrimBox support requires the pinned 'pypdf' dependency. "
            "Install requirements.txt before rendering print output."
        )
    reader = PdfReader(str(pdf_path))
    if not reader.pages:
        raise ValueError("Matplotlib produced an empty PDF; cannot set print boxes.")
    page = reader.pages[0]
    media = [0.0, 0.0, dimensions.document_width_pt, dimensions.document_height_pt]
    bleed_pt = dimensions.bleed_mm * 72.0 / 25.4
    trim = [
        bleed_pt,
        bleed_pt,
        bleed_pt + dimensions.trim_width_pt,
        bleed_pt + dimensions.trim_height_pt,
    ]
    page.mediabox = RectangleObject(media)
    page.trimbox = RectangleObject(trim)
    # Keep the visible page crop equal to the document.  TrimBox remains
    # explicit for imposition software while previews retain the bleed.
    page.cropbox = RectangleObject(media)
    writer = PdfWriter()
    for current_page in reader.pages:
        writer.add_page(current_page)
    if reader.metadata:
        writer.add_metadata({str(key): str(value) for key, value in reader.metadata.items() if value is not None})
    temp_path = pdf_path.with_name(f".{pdf_path.name}.tmp")
    with temp_path.open("wb") as handle:
        writer.write(handle)
    temp_path.replace(pdf_path)
    return {"media_box_pt": media, "trim_box_pt": trim}


def render(cfg: dict[str, Any], config_path: Path) -> Path:
    """Render one deterministic event using the resolved configuration."""
    event = resolve_event(cfg)
    resolved = resolve_config(cfg, event)
    style = resolved["visual"]
    display = resolved["display_metadata"]
    print_cfg = resolved["print"]
    dimensions = resolve_print_dimensions(print_cfg)
    responsive = dict(print_cfg.get("responsive_metrics") or responsive_metrics(dimensions, style))
    debug_paths = bool((cfg.get("debug") or {}).get("paths"))
    paper = dimensions.paper_size
    bleed_mm = dimensions.bleed_mm
    if print_cfg["crop_marks"] and bleed_mm <= 0:
        raise ValueError("print.crop_marks requires print.bleed_mm > 0.")

    cache_dir = cache_dir_from_config(cfg)
    cache_dir.mkdir(parents=True, exist_ok=True)
    loader = Loader(str(cache_dir / "skyfield"))
    eph, eph_path, eph_name = choose_ephemeris(cfg, event, loader)
    stars_df, hip_path = safe_star_dataframe(loader)
    constellation_data, constellation_path = load_constellation_data(cache_dir)

    ts = loader.timescale()
    t = ts.from_datetime(event.utc_dt)
    earth = eph["earth"]
    observer = earth + wgs84.latlon(event.latitude, event.longitude)

    # Keep one topocentric frame for all catalogue and constellation stars.
    star_vector = Star.from_dataframe(stars_df)
    apparent = observer.at(t).observe(star_vector).apparent()
    alt, az, _ = apparent.altaz()
    alt_deg = np.asarray(alt.degrees)
    az_deg = np.asarray(az.degrees)
    x_all, y_all, _ = sky_project(alt_deg, az_deg)
    stars_df = stars_df.copy()
    stars_df["alt_deg"] = alt_deg
    stars_df["az_deg"] = az_deg
    stars_df["x"] = x_all
    stars_df["y"] = y_all

    mag_limit = float(resolved["astronomy"]["magnitude_limit"])
    visible = stars_df[(stars_df["alt_deg"] >= 0.0) & (stars_df["magnitude"] <= mag_limit)].copy()
    coord_by_hip: dict[int, tuple[float, float, float]] = {}
    for hip_id, row in stars_df[["x", "y", "alt_deg"]].iterrows():
        try:
            coord_by_hip[int(hip_id)] = (float(row["x"]), float(row["y"]), float(row["alt_deg"]))
        except Exception:
            continue

    # Solar-system positions are calculated regardless of visibility so the
    # metadata records the geometry that informed the output.
    solar_objects: list[dict[str, Any]] = []
    for label, names in PLANET_SPECS.items():
        body = body_from_candidates(eph, names)
        if body is None:
            continue
        p = observer.at(t).observe(body).apparent()
        obj_alt, obj_az, _ = p.altaz()
        bx, by, _ = sky_project(np.array([obj_alt.degrees]), np.array([obj_az.degrees]))
        solar_objects.append({
            "name": label,
            "alt": float(obj_alt.degrees),
            "az": float(obj_az.degrees),
            "x": float(bx[0]),
            "y": float(by[0]),
        })

    sun = body_from_candidates(eph, ["sun"])
    moon = body_from_candidates(eph, ["moon"])
    sun_alt: float | None = None
    sun_obj: dict[str, Any] | None = None
    moon_info: dict[str, Any] | None = None
    if sun is not None:
        sun_altitude, sun_azimuth, _ = observer.at(t).observe(sun).apparent().altaz()
        sx, sy, _ = sky_project(np.array([sun_altitude.degrees]), np.array([sun_azimuth.degrees]))
        sun_alt = float(sun_altitude.degrees)
        sun_obj = {
            "name": "Sun",
            "alt": float(sun_altitude.degrees),
            "az": float(sun_azimuth.degrees),
            "x": float(sx[0]),
            "y": float(sy[0]),
        }
    if moon is not None:
        moon_altitude, moon_azimuth, _ = observer.at(t).observe(moon).apparent().altaz()
        mx, my, _ = sky_project(np.array([moon_altitude.degrees]), np.array([moon_azimuth.degrees]))
        try:
            illumination = float(almanac.fraction_illuminated(eph, "moon", t))
        except Exception:
            illumination = None
        moon_info = {
            "name": "Moon",
            "alt": float(moon_altitude.degrees),
            "az": float(moon_azimuth.degrees),
            "x": float(mx[0]),
            "y": float(my[0]),
            "illuminated_fraction": illumination,
        }
    twilight = _twilight_state(sun_alt)

    out_cfg = cfg.get("output") or {}
    out_dir_value = str(out_cfg.get("directory") or "./output")
    out_dir = Path(out_dir_value).expanduser()
    if not out_dir.is_absolute():
        out_dir = (config_path.parent / out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    trim_w_mm = dimensions.trim_width_mm
    trim_h_mm = dimensions.trim_height_mm
    doc_w_mm = dimensions.document_width_mm
    doc_h_mm = dimensions.document_height_mm
    w_in, h_in = doc_w_mm / 25.4, doc_h_mm / 25.4
    dpi = int(print_cfg["dpi"])
    bg = style["background"]
    fg = style["foreground"]
    secondary = style["secondary"]

    plt.rcParams["svg.fonttype"] = "path"
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["ps.fonttype"] = 42
    fig = plt.figure(figsize=(w_in, h_in), facecolor=bg)
    fig.patch.set_facecolor(bg)

    # All artwork coordinates are measured against the trim box.  With bleed,
    # only the document canvas grows; the border, circle, and safe area keep
    # their physical relationship to the trim edge.
    trim_x = bleed_mm / doc_w_mm
    trim_y = bleed_mm / doc_h_mm
    trim_x_fraction = trim_w_mm / doc_w_mm
    trim_y_fraction = trim_h_mm / doc_h_mm
    border_cfg = style["border"]
    inset_mm = float(border_cfg["inset_mm"])
    if border_cfg.get("enabled", True):
        rect = Rectangle(
            (trim_x + inset_mm / doc_w_mm, trim_y + inset_mm / doc_h_mm),
            (trim_w_mm - 2 * inset_mm) / doc_w_mm,
            (trim_h_mm - 2 * inset_mm) / doc_h_mm,
            transform=fig.transFigure,
            fill=False,
            linewidth=float(border_cfg["width_mm"]) * 72.0 / 25.4,
            edgecolor=fg,
            alpha=0.92,
        )
        fig.add_artist(rect)

    if print_cfg["crop_marks"]:
        mark_mm = min(bleed_mm * 0.75, 5.0)
        mark = mark_mm / doc_w_mm
        mark_y = mark_mm / doc_h_mm
        x0, x1 = trim_x, trim_x + trim_x_fraction
        y0, y1 = trim_y, trim_y + trim_y_fraction
        line_kwargs = {
            "transform": fig.transFigure,
            "color": fg,
            "linewidth": 0.25 * 72.0 / 25.4,
            "alpha": 0.85,
        }
        for line in (
            Line2D([x0 - mark, x0], [y0, y0], **line_kwargs),
            Line2D([x0, x0], [y0 - mark_y, y0], **line_kwargs),
            Line2D([x1, x1 + mark], [y0, y0], **line_kwargs),
            Line2D([x1, x1], [y0 - mark_y, y0], **line_kwargs),
            Line2D([x0 - mark, x0], [y1, y1], **line_kwargs),
            Line2D([x0, x0], [y1, y1 + mark_y], **line_kwargs),
            Line2D([x1, x1 + mark], [y1, y1], **line_kwargs),
            Line2D([x1, x1], [y1, y1 + mark_y], **line_kwargs),
        ):
            fig.add_artist(line)

    sky_cfg = style["sky"]
    diameter_frac = float(responsive["circle_diameter_page_width"])
    sky_height_trim_fraction = diameter_frac * (trim_w_mm / trim_h_mm)
    ax_w = diameter_frac * trim_x_fraction
    ax_h = diameter_frac * trim_w_mm / doc_h_mm
    ax_top = trim_y + trim_y_fraction * float(sky_cfg["top_fraction"])
    ax_left = trim_x + trim_x_fraction * (0.5 - diameter_frac / 2.0)
    ax_bottom = ax_top - trim_y_fraction * sky_height_trim_fraction
    ax = fig.add_axes([ax_left, ax_bottom, ax_w, ax_h], facecolor=bg)
    ax.set_xlim(-1.035, 1.035)
    ax.set_ylim(-1.035, 1.035)
    ax.set_aspect("equal")
    ax.axis("off")
    horizon = Circle(
        (0, 0),
        1.0,
        fill=False,
        linewidth=float(sky_cfg["horizon_width_mm"]) * 72.0 / 25.4,
        edgecolor=fg,
        alpha=0.92,
        zorder=20,
    )
    ax.add_patch(horizon)

    const_cfg = style["constellations"]
    if bool(const_cfg.get("lines", True)):
        line_width = (
            float(const_cfg["line_width_mm"])
            * float(responsive.get("line_width_scale", 1.0))
            * 72.0
            / 25.4
        )
        line_alpha = float(const_cfg["line_alpha"])
        for constellation in constellation_data.get("constellations", []):
            for poly in constellation.get("lines", []):
                ids = hip_ids_from_poly(poly)
                for a_id, b_id in zip(ids, ids[1:]):
                    point_a = coord_by_hip.get(a_id)
                    point_b = coord_by_hip.get(b_id)
                    if point_a is None or point_b is None:
                        continue
                    if point_a[2] < 0 and point_b[2] < 0:
                        continue
                    line, = ax.plot(
                        [point_a[0], point_b[0]],
                        [point_a[1], point_b[1]],
                        color=secondary,
                        linewidth=line_width,
                        alpha=line_alpha,
                        zorder=2,
                    )
                    line.set_clip_path(horizon)

    star_cfg = style["stars"]
    sizes, alphas = magnitude_sizes(
        visible["magnitude"].to_numpy(),
        style,
        detail_scale=float(responsive.get("star_area_scale", 1.0)),
    )
    order = np.argsort(visible["magnitude"].to_numpy())[::-1]
    vx, vy = visible["x"].to_numpy()[order], visible["y"].to_numpy()[order]
    rgba = np.ones((len(vx), 4))
    rgba[:, :3] = matplotlib.colors.to_rgb(fg)
    rgba[:, 3] = alphas[order]
    ax.scatter(vx, vy, s=sizes[order], c=rgba, edgecolors="none", zorder=5)

    label_candidates = visible_constellation_candidates(constellation_data, coord_by_hip)
    label_texts = [str(c["label"]) for c in label_candidates]
    label_texts.extend(BRIGHT_STAR_NAMES.values())
    label_texts.extend(obj["name"] for obj in solar_objects)
    label_texts.extend(["Moon", "Sun"])
    label_font = choose_font(" ".join(label_texts) or "Andromeda")
    typography = typography_sizes(dimensions, style)
    collision = LabelCollisionManager(ax, fig)
    placement_counts = {
        "constellation": {"placed": 0, "omitted": 0},
        "bright_star": {"placed": 0, "omitted": 0},
        "planet": {"placed": 0, "omitted": 0},
        "moon": {"placed": 0, "omitted": 0},
        "sun": {"placed": 0, "omitted": 0},
    }

    bright_cfg = style["bright_star_labels"]
    if bool(bright_cfg.get("enabled", True)):
        for hip_id in BRIGHT_STAR_NAMES:
            if hip_id in visible.index:
                row = visible.loc[hip_id]
                if math.hypot(float(row["x"]), float(row["y"])) <= 0.92:
                    collision.reserve_anchor(f"star:{hip_id}", float(row["x"]), float(row["y"]), radius_px=4.0)
    planet_cfg = style["planets"]
    if bool(planet_cfg.get("labels", True)):
        for obj in solar_objects:
            if obj["alt"] >= 0:
                collision.reserve_anchor(f"planet:{obj['name']}", obj["x"], obj["y"], radius_px=5.0)
    if bool(planet_cfg.get("show_moon", True)) and moon_info and moon_info["alt"] >= 0:
        collision.reserve_anchor("moon", moon_info["x"], moon_info["y"], radius_px=6.0)
    if bool(planet_cfg.get("show_sun", False)) and sun_obj and sun_obj["alt"] >= 0:
        collision.reserve_anchor("sun", sun_obj["x"], sun_obj["y"], radius_px=6.0)

    if bool(const_cfg.get("labels", True)):
        selected = spaced_labels(
            label_candidates,
            int((responsive.get("label_limits") or {}).get(
                "constellation", const_cfg.get("max_labels", 12)
            )),
            min_dist=0.22,
        )
        for index, candidate in enumerate(selected):
            placed = collision.place(
                str(candidate["label"]).upper(),
                candidate["x"],
                candidate["y"],
                anchor_key=f"constellation:{index}",
                priority=20,
                fontsize=typography["label"],
                fontfamily=label_font,
                color=secondary,
                alpha=0.58,
                offsets=[(0, 0), (0, 8), (0, -8), (10, 0), (-10, 0)],
                ha="center",
                va="center",
            )
            placement_counts["constellation"]["placed" if placed else "omitted"] += 1

    if bool(bright_cfg.get("enabled", True)):
        bright_candidates = []
        for hip_id, name in BRIGHT_STAR_NAMES.items():
            if hip_id not in visible.index:
                continue
            row = visible.loc[hip_id]
            bright_candidates.append({
                "hip_id": hip_id,
                "label": name,
                "x": float(row["x"]),
                "y": float(row["y"]),
                "mag": float(row["magnitude"]),
            })
        bright_candidates.sort(key=lambda c: c["mag"])
        bright_limit = int((responsive.get("label_limits") or {}).get(
            "bright_star", bright_cfg.get("max_labels", 8)
        ))
        for candidate in bright_candidates[:bright_limit]:
            if math.hypot(candidate["x"], candidate["y"]) > 0.90:
                placement_counts["bright_star"]["omitted"] += 1
                continue
            placed = collision.place(
                candidate["label"],
                candidate["x"],
                candidate["y"],
                anchor_key=f"star:{candidate['hip_id']}",
                priority=50,
                fontsize=typography["label"],
                fontfamily=label_font,
                color=fg,
                alpha=0.72,
                offsets=[(4, 3), (4, -6), (-4, 3), (-4, -6), (8, 0), (-8, 0)],
                ha="left",
                va="bottom",
            )
            placement_counts["bright_star"]["placed" if placed else "omitted"] += 1

    if bool(planet_cfg.get("labels", True)):
        for obj in solar_objects:
            if obj["alt"] < 0:
                continue
            ax.scatter(
                [obj["x"]], [obj["y"]],
                s=11 * float(responsive.get("object_marker_scale", 1.0)),
                c=fg,
                zorder=13,
            )
            placed = collision.place(
                obj["name"],
                obj["x"],
                obj["y"],
                anchor_key=f"planet:{obj['name']}",
                priority=80,
                fontsize=typography["label"],
                fontfamily=label_font,
                color=fg,
                alpha=0.84,
                offsets=[(5, 4), (5, -7), (-5, 4), (-5, -7), (10, 0), (-10, 0)],
                ha="left",
                va="bottom",
            )
            placement_counts["planet"]["placed" if placed else "omitted"] += 1

    if bool(planet_cfg.get("show_moon", True)) and moon_info and moon_info["alt"] >= 0:
        ax.scatter(
            [moon_info["x"]], [moon_info["y"]],
            s=22 * float(responsive.get("object_marker_scale", 1.0)),
            facecolors="none", edgecolors=fg, linewidths=0.65, zorder=15,
        )
        placed = collision.place(
            "Moon",
            moon_info["x"],
            moon_info["y"],
            anchor_key="moon",
            priority=90,
            fontsize=typography["label"],
            fontfamily=label_font,
            color=fg,
            alpha=0.84,
            offsets=[(5, 4), (5, -7), (-5, 4), (-5, -7), (10, 0), (-10, 0)],
            ha="left",
            va="bottom",
        )
        placement_counts["moon"]["placed" if placed else "omitted"] += 1

    if bool(planet_cfg.get("show_sun", False)) and sun_obj and sun_obj["alt"] >= 0:
        ax.scatter(
            [sun_obj["x"]], [sun_obj["y"]],
            s=22 * float(responsive.get("object_marker_scale", 1.0)),
            c=fg,
            zorder=15,
        )
        placed = collision.place(
            "Sun",
            sun_obj["x"],
            sun_obj["y"],
            anchor_key="sun",
            priority=90,
            fontsize=typography["label"],
            fontfamily=label_font,
            color=fg,
            alpha=0.84,
            offsets=[(5, 4), (5, -7), (-5, 4), (-5, -7), (10, 0), (-10, 0)],
            ha="left",
            va="bottom",
        )
        placement_counts["sun"]["placed" if placed else "omitted"] += 1

    if bool(display.get("show_cardinal_directions", False)):
        card_font = choose_font("N E S W")
        for label, xx, yy in (("N", 0, 1.015), ("E", -1.015, 0), ("S", 0, -1.015), ("W", 1.015, 0)):
            ax.text(
                xx, yy, label, ha="center", va="center", fontsize=typography["label"],
                fontfamily=card_font, color=secondary, alpha=0.62, zorder=25,
            )

    label_bbox_overlap_count = collision.overlap_count()
    if label_bbox_overlap_count:
        warnings.warn(
            f"Label collision manager left {label_bbox_overlap_count} text-box overlap(s).",
            UserWarning,
        )

    title_value = display.get("title")
    raw_title = str(title_value) if title_value is not None else ""
    title = raw_title if raw_title.strip() else None
    message_value = display.get("custom_message")
    message = str(message_value) if message_value is not None else None
    if message is not None and not message.strip():
        message = None
    all_text = " ".join(
        [str(title or ""), str(message or ""), event.display_place, format_date(event), format_time(event)]
    )
    page_font = choose_font(all_text)
    title_position = _normalise_title_position(
        (style.get("layout") or {}).get("title_position")
    )
    title_layout: dict[str, Any] | None = None
    if title and title_position == "top":
        title_layout = resolve_top_title_layout(
            fig,
            title=title,
            page_font=page_font,
            title_size=typography["title"],
            circle_top=ax_top,
            circle_bottom=ax_bottom,
            trim_height_mm=trim_h_mm,
            trim_bottom_fraction=trim_y,
            safe_inset_mm=inset_mm,
            style=style,
            document_height_mm=doc_h_mm,
        )
        ax_top = float(title_layout["circle_top"])
        ax_bottom = float(title_layout["circle_bottom"])
        # The axes already contain the calculated stars and labels. Moving
        # the axes as a whole changes only their page placement and leaves
        # the astronomical projection and all celestial anchors untouched.
        ax.set_position([ax_left, ax_bottom, ax_w, ax_h])
        responsive["circle_top_mm"] = float(title_layout["circle_top_mm"])
        responsive["circle_bottom_mm"] = float(title_layout["circle_bottom_mm"])
        responsive["sky_circle_shift_mm"] = float(title_layout["sky_shift_mm"])
    resolved["print"]["responsive_metrics"] = responsive

    metadata_lines: list[str] = []
    if bool(display.get("show_location", True)):
        metadata_lines.append(event.display_place)
    date_time_parts: list[str] = []
    if bool(display.get("show_date", True)):
        date_time_parts.append(format_date(event))
    if bool(display.get("show_time", True)):
        date_time_parts.append(format_time(event))
    if date_time_parts:
        metadata_lines.append(" · ".join(date_time_parts))
    if bool(display.get("show_coordinates", False)):
        ns = "N" if event.latitude >= 0 else "S"
        ew = "E" if event.longitude >= 0 else "W"
        metadata_lines.append(f"{abs(event.latitude):.4f}°{ns}  {abs(event.longitude):.4f}°{ew}")
    if bool(display.get("show_timezone", False)):
        metadata_lines.append(event.timezone_name)

    # Long place names are wrapped by measured width; user-supplied message
    # content is kept verbatim apart from layout line breaks.
    layout_cfg = style.get("layout") or {}
    trim_width_px = fig.bbox.width * trim_x_fraction
    metadata_width = trim_width_px * float(layout_cfg.get("max_metadata_width_fraction", 0.78))
    wrapped_metadata: list[str] = []
    for line in metadata_lines:
        wrapped_metadata.extend(
            wrap_text_by_width(
                line,
                fig=fig,
                fontfamily=page_font,
                fontsize=typography["metadata"],
                max_width_px=metadata_width,
            )
        )
    metadata_lines = wrapped_metadata

    layout = build_vertical_layout(
        fig,
        title=title,
        message=message,
        metadata_lines=metadata_lines,
        page_font=page_font,
        sizes=typography,
        circle_bottom=ax_bottom,
        trim_height_mm=trim_h_mm,
        trim_bottom_fraction=trim_y,
        safe_inset_mm=inset_mm,
        style=style,
        document_height_mm=doc_h_mm,
        content_width_px=trim_width_px,
        title_position=title_position,
        title_layout=title_layout,
        circle_top=ax_top,
    )
    max_text_width = trim_width_px * float(layout_cfg.get("max_message_width_fraction", 0.78))
    if title and _text_width_px(fig, title, page_font, typography["title"]) > max_text_width:
        raise ValueError("Title is wider than the safe typography area; shorten it or choose a larger paper.")

    positions = layout["positions"]
    if message and "message" in positions:
        fig.text(
            0.5,
            positions["message"],
            "\n".join(layout["message_lines"]),
            ha="center",
            va="center",
            color=fg,
            alpha=0.92,
            fontsize=typography["message"],
            fontfamily=page_font,
            linespacing=float(layout_cfg.get("message_linespacing", 1.45)),
        )
    if title and "title" in positions:
        title_typography = style.get("typography") or {}
        fig.text(
            0.5,
            positions["title"],
            title,
            ha="center",
            va="center",
            color=title_typography.get("title_color", fg),
            alpha=float(title_typography.get("title_alpha", 0.95)),
            fontsize=typography["title"],
            fontfamily=page_font,
            weight=title_typography.get("title_weight", "medium"),
        )
    if metadata_lines and "metadata" in positions:
        fig.text(
            0.5,
            positions["metadata"],
            "\n".join(metadata_lines),
            ha="center",
            va="center",
            color=secondary,
            alpha=0.82,
            fontsize=typography["metadata"],
            fontfamily=page_font,
            linespacing=float(layout_cfg.get("metadata_linespacing", 1.35)),
        )

    svg_path = out_dir / "star-map.svg"
    pdf_path = out_dir / "star-map-print.pdf"
    png_path = out_dir / "star-map-preview.png"
    fig.savefig(svg_path, format="svg", facecolor=bg, bbox_inches=None)
    fig.savefig(pdf_path, format="pdf", facecolor=bg, bbox_inches=None)
    fig.savefig(png_path, format="png", facecolor=bg, dpi=dpi, bbox_inches=None)
    plt.close(fig)
    pdf_boxes = apply_pdf_boxes(pdf_path, dimensions)

    moon_fraction = moon_info["illuminated_fraction"] if moon_info else None
    source_data = {
        "ephemeris": _source_record(
            filename=eph_name,
            version=eph_name.removesuffix(".bsp"),
            sha256=sha256_file(eph_path),
            source_id="NASA/JPL Solar System Dynamics",
            path=eph_path,
            debug=debug_paths,
        ),
        "star_catalog": _source_record(
            filename=hip_path.name,
            version="Hipparcos",
            sha256=sha256_file(hip_path) if hip_path.exists() else None,
            source_id="ESA Hipparcos via Skyfield",
            path=hip_path,
            debug=debug_paths,
        ),
        "constellations": _source_record(
            filename=constellation_path.name,
            version=STELLARIUM_COMMIT,
            sha256=sha256_file(constellation_path),
            source_id="Stellarium/stellarium-skycultures western/index.json",
            path=constellation_path,
            debug=debug_paths,
        ),
    }
    resolved["astronomy"].update({
        "data_sources": source_data,
        "sun_altitude_deg": sun_alt,
        "moon_illuminated_fraction": moon_fraction,
        "twilight": {
            "state": twilight,
            "sun_altitude_deg": sun_alt,
            "thresholds_deg": {"day": 0, "civil": -6, "nautical": -12, "astronomical": -18},
        },
        "solar_system_objects": solar_objects,
        "label_placement": placement_counts,
        "label_bbox_overlap_count": label_bbox_overlap_count,
    })
    actual_png_width, actual_png_height = read_png_dimensions(png_path)
    png_pixel_dimensions = {
        "width": actual_png_width,
        "height": actual_png_height,
    }
    resolved["print"].update({
        "pdf_boxes": {
            "units": "pt",
            **pdf_boxes,
        },
        "png_pixel_dimensions": png_pixel_dimensions,
    })
    resolved["output"]["directory"] = str(out_dir) if debug_paths else out_dir.name

    metadata: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "event": {
            "input_place": event.place,
            "display_place": event.display_place,
            "resolved_coordinates": {
                "latitude_deg": event.latitude,
                "longitude_deg": event.longitude,
            },
            "timezone": event.timezone_name,
            "local_time": event.local_dt.isoformat(),
            "utc_time": event.utc_dt.isoformat(),
            "fold": event.fold,
            "utc_offset": event.utc_offset,
            "time_precision": event.time_precision,
        },
        "astronomy": {
            **resolved["astronomy"],
            "projection": "azimuthal_equidistant_zenith_centered",
            "orientation": "north_up_east_left",
            "horizon_model": "geometric_0deg",
            "atmospheric_refraction": False,
        },
        "display_metadata": display,
        "design": {
            "style_preset": resolved["style_preset"],
            "style": str(style.get("name", "museum")),
            "paper_size": paper,
            "size_mode": dimensions.size_mode,
            "dimension_source": dimensions.size_mode,
            "orientation": print_cfg["orientation"],
            "trim_width_mm": trim_w_mm,
            "trim_height_mm": trim_h_mm,
            "document_width_mm": doc_w_mm,
            "document_height_mm": doc_h_mm,
            "bleed_mm": bleed_mm,
            "crop_marks": bool(print_cfg["crop_marks"]),
            "preview_dpi": dpi,
            "pdf_boxes": {"units": "pt", **pdf_boxes},
            "png_pixel_dimensions": png_pixel_dimensions,
            "responsive_metrics": responsive,
            "label_limits": responsive.get("label_limits", {}),
            "typography_pt": typography,
            "layout": layout,
        },
        "custom_message": {
            "mode": "provided" if message else "none",
            "text": message,
            "rendered_lines": layout["message_lines"] if message else [],
        },
        "software": {
            "python": sys.version.split()[0],
            "renderer": RENDERER_VERSION,
            "skyfield": __import__("skyfield").__version__,
            "matplotlib": matplotlib.__version__,
            "numpy": np.__version__,
            "fonttools": __import__("fontTools").__version__,
            "pypdf": __import__("pypdf").__version__,
        },
        "outputs": {
            "svg": svg_path.name,
            "pdf": pdf_path.name,
            "png": png_path.name,
            "metadata": "metadata.json",
            "accuracy": "accuracy.txt",
            "resolved_config": "resolved-config.yaml",
        },
    }
    if debug_paths:
        metadata["event"]["geocoder_result"] = event.geocoder_result
        metadata["outputs"].update({
            "svg_path": str(svg_path),
            "pdf_path": str(pdf_path),
            "png_path": str(png_path),
        })

    (out_dir / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    accuracy = f"""ASTRONOMICAL DATA

Observation location:
{event.place}
Printed label: {event.display_place}
{event.latitude:.6f}, {event.longitude:.6f}

Local civil time:
{event.local_dt.isoformat()}

UTC:
{event.utc_dt.isoformat()}

UTC offset:
{event.utc_offset}

DST fold:
{event.fold}

Time precision:
{event.time_precision}

Timezone:
{event.timezone_name}

Ephemeris:
{eph_name}

Star catalog:
Hipparcos

Limiting magnitude:
{mag_limit:.2f}

Constellation line source:
Stellarium western sky culture
{STELLARIUM_COMMIT}

Projection:
Azimuthal equidistant, zenith-centered
North up, East left

Horizon:
Geometric altitude >= 0 degrees

Atmospheric refraction:
Not applied

Twilight classification:
{twilight}

Sun altitude:
{sun_alt if sun_alt is not None else "unavailable"}

Moon illuminated fraction:
{moon_fraction if moon_fraction is not None else "unavailable"}

Print document:
{doc_w_mm:.2f} × {doc_h_mm:.2f} mm including {bleed_mm:.2f} mm bleed; trim {trim_w_mm:.2f} × {trim_h_mm:.2f} mm
Crop marks: {"on" if print_cfg["crop_marks"] else "off"}
Style preset: {resolved["style_preset"]}
Size mode: {dimensions.size_mode}
Responsive detail scale: {float(responsive.get("detail_scale", 1.0)):.4f}
Circle diameter: {float(responsive.get("circle_diameter_mm", 0.0)):.2f} mm
Label limits: {responsive.get("label_limits", {})}
PDF MediaBox (pt): {pdf_boxes["media_box_pt"]}
PDF TrimBox (pt): {pdf_boxes["trim_box_pt"]}

Notes:
This chart represents computed astronomical positions relative to the observer.
This is an astronomical geometry map, not a naked-eye visibility simulation.
It does not model local terrain, weather, clouds, light pollution, or photographic appearance.
A chart made from an approximate time should not be represented as exact.
"""
    (out_dir / "accuracy.txt").write_text(accuracy, encoding="utf-8")

    resolved["data"]["sources"] = source_data
    (out_dir / "resolved-config.yaml").write_text(
        yaml.safe_dump(resolved, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )

    print("Rendered:")
    print(f"  SVG: {svg_path}")
    print(f"  PDF: {pdf_path}")
    print(f"  PNG: {png_path}")
    print(f"  Metadata: {out_dir / 'metadata.json'}")
    print(f"  Accuracy: {out_dir / 'accuracy.txt'}")
    print(f"  Resolved config: {out_dir / 'resolved-config.yaml'}")
    return out_dir


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render a print-first astronomical commemorative star map."
    )
    parser.add_argument("--config", required=True, help="YAML request file.")
    parser.add_argument(
        "--resolve-only",
        action="store_true",
        help="Resolve place/time and print metadata without downloading astronomy data.",
    )
    args = parser.parse_args()

    config_path = Path(args.config).expanduser().resolve()
    cfg = load_yaml(config_path)

    if args.resolve_only:
        event = resolve_event(cfg)
        result = {
            "display_place": event.display_place,
            "latitude": event.latitude,
            "longitude": event.longitude,
            "timezone": event.timezone_name,
            "local_time": event.local_dt.isoformat(),
            "utc_time": event.utc_dt.isoformat(),
            "fold": event.fold,
            "utc_offset": event.utc_offset,
            "time_precision": event.time_precision,
        }
        if bool((cfg.get("debug") or {}).get("paths")):
            result["geocoder_result"] = event.geocoder_result
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    render(cfg, config_path)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
