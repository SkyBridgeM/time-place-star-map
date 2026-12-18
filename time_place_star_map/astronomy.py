"""Sky projection, local civil time, catalogues and font coverage for Studio."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import re
import time
import urllib.request
import weakref
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Any, Callable
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import numpy as np
from matplotlib.ft2font import FT2Font
from matplotlib import font_manager
from skyfield.api import Loader, load_file
from skyfield.data import hipparcos
import tzfpy

from . import __version__, mirrors

HIPPARCOS_SHA256 = "58ceabb104d647160d9437ce6e513a02a036bb4ad9f8879a5a22fd52943616e0"
HIPPARCOS_SOURCES = (
    hipparcos.URL,
    "https://vizier.cfa.harvard.edu/ftp/cats/I/239/hip_main.dat",
)
HIPPARCOS_CN = "http://vizier.china-vo.org/ftp/cats/I/239/hip_main.dat"
DE440S_SHA256 = "c1c7feeab882263fc493a9d5a5b2ddd71b54826cdf65d8d17a76126b260a49f2"
DE440S_NAIF = "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp"
_download_lock = Lock()
_file_locks = weakref.WeakValueDictionary()


def _file_lock(path: Path):
    with _download_lock:
        return _file_locks.setdefault(path, Lock())


logger = logging.getLogger(__name__)

STELLARIUM_COMMIT = "014fbb5e59233d133c22f9811af96b67d05a95c9"
STELLARIUM_CONSTELLATIONS_URL = (
    "https://raw.githubusercontent.com/Stellarium/stellarium-skycultures/"
    f"{STELLARIUM_COMMIT}/western/index.json"
)

STELLARIUM_SHA256 = "a861accd345249a185a5ecfc2a516f34291c0aa52f4bb8d8337ffc53e9cef6b9"
_SKY_PATH = f"/gh/Stellarium/stellarium-skycultures@{STELLARIUM_COMMIT}/western/index.json"
STELLARIUM_CDN = "https://cdn.jsdelivr.net" + _SKY_PATH
STELLARIUM_CN = "https://cdn.jsdmirror.com" + _SKY_PATH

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
    fold: int = 0
    utc_offset: str = "+00:00"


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


def _prefer_cn() -> bool:
    return os.environ.get("TPSM_MIRROR", "").strip().lower() == "cn"


DE440S_SIZE = 32726016
DE440S_PREFIX_SHA256 = "39bfc4dc084b8ee0e3a3aa636c2cee436a6d72789722b04aec2af70270e584c3"
HIPPARCOS_SIZE = 53316318
HIPPARCOS_PREFIX_SHA256 = "e12b6570c9a2b2bcbc0bb8b4bd868c67b4e6a39666aadeff233e3644792ba2e2"
STELLARIUM_SIZE = 107520
STELLARIUM_PREFIX_SHA256 = "ca0a5d551b3faae13ccfb77bacbf4dc8d55788d0e395ff3a8f4fc70e33572a9e"

ProgressCallback = Callable[[dict[str, Any]], None]
_progress_lock = Lock()
_progress_listeners: list[ProgressCallback] = []


def add_progress_listener(callback: ProgressCallback) -> None:
    with _progress_lock:
        if callback not in _progress_listeners:
            _progress_listeners.append(callback)


def remove_progress_listener(callback: ProgressCallback) -> None:
    with _progress_lock:
        if callback in _progress_listeners:
            _progress_listeners.remove(callback)


def offline_dataset_specs(cache_dir: Path | None = None) -> tuple[dict[str, Any], ...]:
    cache = cache_dir if cache_dir is not None else cache_dir_from_config({})
    return (
        {
            "id": "de440s",
            "label": "JPL 星历 (DE440s)",
            "filename": "de440s.bsp",
            "path": cache / "skyfield" / "de440s.bsp",
            "expected_bytes": DE440S_SIZE,
            "sha256": DE440S_SHA256,
        },
        {
            "id": "hipparcos",
            "label": "Hipparcos 星表",
            "filename": "hip_main.dat",
            "path": cache / "skyfield" / "hip_main.dat",
            "expected_bytes": HIPPARCOS_SIZE,
            "sha256": HIPPARCOS_SHA256,
        },
        {
            "id": "stellarium",
            "label": "Stellarium 星座连线",
            "filename": f"western-{STELLARIUM_COMMIT}.json",
            "path": cache / "stellarium" / f"western-{STELLARIUM_COMMIT}.json",
            "expected_bytes": STELLARIUM_SIZE,
            "sha256": STELLARIUM_SHA256,
        },
    )


@lru_cache(maxsize=64)
def _digest(path: Path, revision: tuple[int, ...]) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def cache_status(
    cache_dir: Path | None = None, *, verify_hash: bool = True
) -> dict[str, Any]:
    """Inspect local astronomy cache status without modifying or deleting any file."""
    cache = cache_dir if cache_dir is not None else cache_dir_from_config({})
    datasets = []
    missing = []
    corrupted = []
    for spec in offline_dataset_specs(cache):
        path: Path = spec["path"]
        actual_bytes = None
        if not path.exists():
            state = "missing"
            missing.append(spec["filename"])
        else:
            try:
                stat = path.stat()
                actual_bytes = stat.st_size
                if verify_hash:
                    revision = (stat.st_dev, stat.st_ino, stat.st_size,
                                stat.st_mtime_ns, stat.st_ctime_ns)
                    ok = _digest(path, revision) == spec["sha256"]
                else:
                    ok = actual_bytes == spec["expected_bytes"]
                state = "ready" if ok else "corrupted"
            except OSError:
                state = "corrupted"
            if state == "corrupted":
                corrupted.append(spec["filename"])
        datasets.append(
            {
                "id": spec["id"],
                "label": spec["label"],
                "filename": spec["filename"],
                "expected_bytes": spec["expected_bytes"],
                "actual_bytes": actual_bytes,
                "state": state,
                "offline_ready": state == "ready",
            }
        )
    ready_count = sum(1 for item in datasets if item["state"] == "ready")
    return {
        "offline_ready": ready_count == len(datasets),
        "ready_count": ready_count,
        "total_count": len(datasets),
        "missing": missing,
        "corrupted": corrupted,
        "datasets": datasets,
        "cache_dir": str(cache),
        "mirror_mode": "cn" if _prefer_cn() else "auto",
    }


def _emit(
    progress: ProgressCallback | None,
    stage: str,
    filename: str,
    label: str,
    message: str,
    *,
    downloaded: int | None = None,
    total: int | None = None,
) -> None:
    with _progress_lock:
        listeners = list(_progress_listeners)
    if progress is None and not listeners:
        return
    event = {
        "stage": stage,
        "dataset": filename,
        "label": label,
        "message": message,
        "downloaded": downloaded,
        "total": total,
    }
    for cb in ([progress] if progress is not None else []) + listeners:
        try:
            cb(event)
        except Exception:
            logger.debug("Progress callback failed", exc_info=True)


def _download(
    url: str,
    target: Path,
    size: int,
    *,
    progress: ProgressCallback | None = None,
    filename: str = "",
    label: str = "",
    has_fallback: bool = False,
    variable_size: bool = False,
) -> str:
    request = urllib.request.Request(
        url, headers={"User-Agent": f"time-place-star-map/{__version__}"}
    )
    digest = hashlib.sha256()
    timeout = 8 if has_fallback else 30
    with urllib.request.urlopen(request, timeout=timeout) as response, target.open("wb") as f:
        header_len = (getattr(response, "headers", None) or {}).get("Content-Length")
        total = None if variable_size else size
        if header_len and str(header_len).isdigit():
            total = int(header_len)
        downloaded = 0
        started = time.monotonic()
        checkpoint = 0
        # read1 returns available bytes even when the server trickles data.
        read = getattr(response, "read1", response.read)
        while chunk := read(128 * 1024):
            if has_fallback:
                now = time.monotonic()
                elapsed = now - started
                if elapsed >= 6:
                    if downloaded + len(chunk) - checkpoint < elapsed * 128 * 1024:
                        raise TimeoutError("下载持续低于 128 KiB/s，切换镜像")
                    started, checkpoint = now, downloaded + len(chunk)
            if f.tell() + len(chunk) > size:
                raise ValueError("Unexpected file size")
            digest.update(chunk)
            f.write(chunk)
            downloaded += len(chunk)
            _emit(
                progress,
                "downloading",
                filename or target.name,
                label or target.name,
                f"正在下载 {label or target.name}",
                downloaded=downloaded,
                total=total,
            )
    return digest.hexdigest()


def _verified_file(
    path: Path,
    sources: tuple[str, ...],
    digest: str,
    size: int,
    prefix_sha256: str,
    *,
    label: str | None = None,
    fresh_probe: bool = False,
    progress: ProgressCallback | None = None,
) -> Path:
    """Never expose a partial or unverified replacement to the renderer."""
    display = label or path.name
    with _file_lock(path):
        path.parent.mkdir(parents=True, exist_ok=True)
        _emit(progress, "checking", path.name, display, f"正在检查本地缓存 {display}")
        was_corrupted = False
        if path.exists():
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() == digest:
                    _emit(progress, "ready", path.name, display, f"{display} 已就绪（可离线使用）")
                    return path
            was_corrupted = True
            logger.warning("SHA-256 mismatch in %s, downloading again", path)
        stamp = None
        urls = list(sources)
        if (fresh_probe or not _prefer_cn()) and len(sources) > 1:
            _emit(progress, "probing", path.name, display, f"正在为 {display} 测速选源")
            if fresh_probe:
                urls = mirrors._rank(sources, size, prefix_sha256)
            else:
                urls, stamp = mirrors.order(path, sources, size, prefix_sha256)
        failures = []
        for url in urls:
            with TemporaryDirectory(dir=path.parent) as tmp:
                candidate = Path(tmp) / path.name
                try:
                    _emit(
                        progress,
                        "downloading",
                        path.name,
                        display,
                        f"正在下载 {display}",
                        downloaded=0,
                        total=size if size > 0 else None,
                    )
                    actual = _download(
                        url,
                        candidate,
                        size,
                        progress=progress,
                        filename=path.name,
                        label=display,
                        has_fallback=url != urls[-1],
                    )
                    _emit(progress, "verifying", path.name, display, f"正在校验 {display} (SHA-256)")
                    if actual != digest:
                        raise ValueError("SHA-256 mismatch")
                except (OSError, HTTPException, ValueError) as exc:
                    logger.warning("Download failed from %s: %s", url, exc)
                    failures.append(f"{url} ({exc})")
                    continue
                candidate.replace(path)
                if stamp is not None:
                    mirrors.remember(path, urls, stamp, url)
                logger.info("Verified %s from %s", path.name, url)
                _emit(progress, "ready", path.name, display, f"{display} 校验通过，可离线使用")
                return path
        reason = "本地文件已损坏且重新下载失败" if was_corrupted else "本地缺少该文件且无法联网获取"
        msg = (
            f"无法获取通过 SHA-256 校验的 {path.name}（{reason}）。"
            "已校验的其他缓存文件保持完好，请检查网络后重试（或设置 TPSM_MIRROR=cn）。"
            + " / ".join(failures)
        )
        _emit(progress, "error", path.name, display, msg)
        raise RuntimeError(msg)


def ensure_de440s(loader: Loader, *, progress: ProgressCallback | None = None) -> Path:
    name = "de440s.bsp"
    sources = (loader.build_url(name), DE440S_NAIF)
    if _prefer_cn():
        sources = sources[::-1]
    return _verified_file(
        Path(loader.path_to(name)),
        sources,
        DE440S_SHA256,
        DE440S_SIZE,
        DE440S_PREFIX_SHA256,
        label="JPL 星历 (DE440s)",
        progress=progress,
    )


def ensure_hipparcos(loader: Loader, *, progress: ProgressCallback | None = None) -> Path:
    sources = (*HIPPARCOS_SOURCES, HIPPARCOS_CN)
    if _prefer_cn():
        sources = (HIPPARCOS_CN, *HIPPARCOS_SOURCES)
    return _verified_file(
        Path(loader.path_to("hip_main.dat")),
        sources,
        HIPPARCOS_SHA256,
        HIPPARCOS_SIZE,
        HIPPARCOS_PREFIX_SHA256,
        label="Hipparcos 星表",
        progress=progress,
    )


def prepare_data(
    cache_dir: Path | None = None, *, progress: ProgressCallback | None = None
) -> dict[str, Any]:
    """Verify and download all core offline datasets, reporting stage progress."""
    cache = cache_dir if cache_dir is not None else cache_dir_from_config({})
    loader = Loader(str(cache / "skyfield"))
    ensure_de440s(loader, progress=progress)
    ensure_hipparcos(loader, progress=progress)
    load_constellation_data(cache, progress=progress)
    return cache_status(cache, verify_hash=True)


def timezone_at(lat: float, lon: float) -> str | None:
    """Resolve an IANA timezone name from (latitude, longitude) offline via tzfpy."""
    lat_f = float(lat)
    lon_f = float(lon)
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
        return None
    # tzfpy.get_tz takes (longitude, latitude).
    name = tzfpy.get_tz(lon_f, lat_f)
    if not name:
        return None
    try:
        ZoneInfo(name)
    except Exception:
        return None
    return name


def resolve_timezone(event_cfg: dict[str, Any], lat: float, lon: float) -> str:
    explicit = event_cfg.get("timezone")
    if explicit:
        try:
            ZoneInfo(str(explicit))
        except Exception as exc:
            raise ValueError(f"Invalid IANA timezone {explicit!r}: {exc}") from exc
        return str(explicit)

    name = timezone_at(lat, lon)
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
        if actual_delta is None or actual_delta != _offset_to_timedelta(
            expected_offset
        ):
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

    lat, lon = float(ecfg["latitude"]), float(ecfg["longitude"])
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
        fold=int(local_dt.fold),
        utc_offset=_timedelta_to_offset(local_dt.utcoffset()),
    )


def ephemeris_name(year: int) -> str:
    if 1849 <= year <= 2150:
        name = "de440s.bsp"
    elif 1550 <= year <= 2650:
        name = "de440.bsp"
    else:
        raise RuntimeError(
            "This package does not auto-download a multi-gigabyte long-range ephemeris "
            f"for year {year}. Choose a year within 1550–2650."
        )

    return name


def choose_ephemeris(
    cfg: dict[str, Any], event: Event, loader: Loader
) -> tuple[Any, Path, str]:
    override = (cfg.get("data") or {}).get("ephemeris_path")
    if override:
        path = Path(str(override)).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"Configured ephemeris_path does not exist: {path}")
        return load_file(str(path)), path, path.name

    name = ephemeris_name(event.utc_dt.year)
    if name == "de440s.bsp":
        path = ensure_de440s(loader)
        return load_file(str(path)), path, name
    eph = loader(name)
    path = loader.path_to(name)
    return eph, Path(path), name


def load_constellation_data(
    cache_dir: Path, *, progress: ProgressCallback | None = None
) -> tuple[dict[str, Any], Path]:
    path = cache_dir / "stellarium" / f"western-{STELLARIUM_COMMIT}.json"
    sources = (STELLARIUM_CONSTELLATIONS_URL, STELLARIUM_CDN, STELLARIUM_CN)
    if _prefer_cn():
        sources = (STELLARIUM_CN, STELLARIUM_CDN, STELLARIUM_CONSTELLATIONS_URL)
    _verified_file(
        path,
        sources,
        STELLARIUM_SHA256,
        STELLARIUM_SIZE,
        STELLARIUM_PREFIX_SHA256,
        label="Stellarium 星座连线",
        progress=progress,
    )
    return json.loads(path.read_text(encoding="utf-8")), path


def sky_project(
    alt_deg: np.ndarray, az_deg: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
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
        (0x2E80, 0x2FFF),  # CJK radicals and punctuation
        (0x1100, 0x11FF),  # Hangul Jamo
        (0x3040, 0x30FF),  # Hiragana/Katakana
        (0x3130, 0x318F),  # Hangul compatibility Jamo
        (0x31F0, 0x31FF),  # Katakana extensions
        (0x3400, 0x4DBF),  # CJK extension A
        (0x4E00, 0x9FFF),  # CJK unified ideographs
        (0xAC00, 0xD7AF),  # Hangul syllables
        (0xF900, 0xFAFF),  # CJK compatibility ideographs
        (0xFF65, 0xFF9F),  # half-width Katakana
    )
    return any(any(start <= ord(ch) <= end for start, end in ranges) for ch in text)


class FontCoverageError(ValueError):
    """Raised when no installed font contains every requested glyph."""


@lru_cache(maxsize=256)
def _font_cmap(path: str) -> frozenset[int]:
    """Read all Unicode cmap tables, including every face in a TTC."""
    font = FT2Font(path)
    points = set(font.get_charmap())
    for index in range(1, font.num_faces):
        points.update(FT2Font(path, face_index=index).get_charmap())
    return frozenset(points)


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


def _parse_stars(stream):
    # Hipparcos I/239 H1, H5, H8–9, H11–13. Preserve missing astrometry as NaN.
    for line in stream:
        fields = line.split(b"|", 14)
        if all(fields[i].strip() for i in (5, 8, 9)):
            yield (int(fields[1]), *(float(fields[i].strip() or b"nan")
                                    for i in (5, 8, 9, 11, 12, 13)))


def load_stars(loader: Loader) -> np.recarray:
    dtype = [("hip", "i4")] + [(name, "f8") for name in (
        "magnitude", "ra_degrees", "dec_degrees", "parallax_mas",
        "ra_mas_per_year", "dec_mas_per_year",
    )]
    with ensure_hipparcos(loader).open("rb") as stream:
        return np.fromiter(_parse_stars(stream), dtype=dtype).view(np.recarray)


def hip_ids_from_poly(poly: list[Any]) -> list[int]:
    """Extract Hipparcos IDs while ignoring Stellarium line-style markers."""
    ids = []
    for value in poly:
        try:
            ids.append(int(value))
        except (TypeError, ValueError):
            continue
    return ids
