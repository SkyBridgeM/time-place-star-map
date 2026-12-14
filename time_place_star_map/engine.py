"""Thin, GUI-independent API around the stable v1.2 renderer.

The original command-line renderer remains the source of truth for astronomy,
layout, and print output.  :class:`StarMapEngine` adds a small application
boundary for location search, project files, preview/export results, and
serialised rendering.  No NiceGUI symbols are imported here.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
import traceback
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence
from zoneinfo import ZoneInfo

import yaml

from scripts import render_star_map as renderer

from .errors import (
    AmbiguousLocationError,
    ExportError,
    LocationError,
    LocationNotFoundError,
    ProjectFileError,
    RenderError,
    StarMapError,
    ValidationError,
)
from .models import (
    ExportResult,
    LocationCandidate,
    PreviewResult,
    ProjectDocument,
    RenderResult,
    ResolvedLocation,
)


SUPPORTED_EXPORT_FORMATS = ("pdf", "svg", "png")
PROJECT_FORMAT = "time-place-star-map"
PROJECT_VERSION = "1.4.0"
STYLE_PRESETS = ("framed", "minimal", "archive")
DEFAULT_STYLE_PRESET = "framed"
STYLE_PRESET_LABELS = {
    "framed": "装框纪念（默认）",
    "minimal": "极简",
    "archive": "档案",
}



def _copy_mapping(value: Mapping[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(dict(value))


def _normalise_query(value: str) -> str:
    return " ".join(str(value).strip().split()).casefold()


def normalise_style_preset(value: Any, *, default: str = DEFAULT_STYLE_PRESET) -> str:
    """Return one of the public style preset identifiers.

    The GUI uses the English identifiers as the serialised contract while the
    visible selector is translated.  Accepting the labels here is useful for
    small integrations and costs nothing for project-file compatibility.
    """

    aliases = {
        "装框纪念（默认）": "framed",
        "装框纪念(默认)": "framed",
        "装框纪念": "framed",
        "极简": "minimal",
        "档案": "archive",
    }
    raw = str(value or "").strip()
    if not raw:
        fallback = str(default or DEFAULT_STYLE_PRESET).strip().casefold()
        if fallback not in STYLE_PRESETS:
            raise ValidationError(f"style_preset must be one of {', '.join(STYLE_PRESETS)}.")
        return fallback
    candidate = aliases.get(raw, raw.casefold())
    if candidate not in STYLE_PRESETS:
        raise ValidationError(
            f"style_preset must be one of {', '.join(STYLE_PRESETS)}; got {value!r}."
        )
    return candidate


def _validate_coordinates(latitude: Any, longitude: Any) -> tuple[float, float]:
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Latitude and longitude must be numbers.") from exc
    if not (-90.0 <= lat <= 90.0):
        raise ValidationError("Latitude must be between −90° and 90°.")
    if not (-180.0 <= lon <= 180.0):
        raise ValidationError("Longitude must be between −180° and 180°.")
    return lat, lon


def _validate_timezone(value: Any) -> str:
    name = str(value or "").strip()
    if not name:
        raise ValidationError("An IANA timezone is required for manual coordinates.")
    try:
        ZoneInfo(name)
    except Exception as exc:
        raise ValidationError(f"Invalid IANA timezone “{name}”.") from exc
    return name


class StarMapEngine:
    """Stable application API for previewing and exporting star maps.

    Parameters are intentionally small.  ``cache_directory`` controls both
    astronomy downloads and the geocoder-independent timezone cache, while
    ``output_directory`` is used when a config does not provide one.  All
    paths are optional and may be overridden per operation.
    """

    _global_render_lock = threading.RLock()

    def __init__(
        self,
        *,
        cache_directory: str | os.PathLike[str] | None = None,
        output_directory: str | os.PathLike[str] | None = None,
        geocoder_user_agent: str = "time-place-star-map/1.4.0 (+local GUI)",
        geocoder_timeout: int = 15,
        geocoder: Any | None = None,
    ) -> None:
        self.project_root = Path(renderer.SKILL_ROOT).resolve()
        self.cache_directory = (
            Path(cache_directory).expanduser().resolve()
            if cache_directory
            else None
        )
        self.output_directory = (
            Path(output_directory).expanduser().resolve()
            if output_directory
            else None
        )
        self.geocoder_user_agent = geocoder_user_agent
        self.geocoder_timeout = int(geocoder_timeout)
        self._geocoder = geocoder
        self._location_cache: dict[tuple[str, int], tuple[LocationCandidate, ...]] = {}
        self._timezone_cache: dict[tuple[float, float], str | None] = {}
        self._render_lock = threading.RLock()

    @property
    def render_lock(self) -> threading.RLock:
        """The per-engine lock used to keep Matplotlib renders serial."""

        return self._render_lock

    def clear_caches(self) -> None:
        """Clear session geocoder/timezone results without touching disk data."""

        self._location_cache.clear()
        self._timezone_cache.clear()

    def style_preset_defaults(self, preset: Any = DEFAULT_STYLE_PRESET) -> dict[str, Any]:
        """Return visual defaults for a GUI style preset.

        This boundary deliberately asks for visual defaults only, so switching
        the selector never attempts to resolve a date or location.
        """

        selected = normalise_style_preset(preset)
        try:
            return _copy_mapping(renderer.resolve_style_preset(selected))
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    def apply_style_preset(
        self,
        config: Mapping[str, Any],
        preset: Any = DEFAULT_STYLE_PRESET,
    ) -> dict[str, Any]:
        """Apply visual preset defaults while preserving event/text/print data.

        This is a config transformation only.  It intentionally does not call
        :meth:`resolve_config`, geocoding, or astronomy code, which makes it
        safe for a GUI style switch while a form has incomplete event fields.
        """

        selected = normalise_style_preset(preset)
        try:
            result = renderer.apply_style_preset(_copy_mapping(config), selected)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc
        if not isinstance(result, Mapping):
            raise ValidationError("The renderer returned an invalid style preset config.")
        return _copy_mapping(result)

    @staticmethod
    def repeated_time_offsets(date: str, time: str, timezone: str) -> dict[int, str]:
        """Offer both UTC offsets only when a wall time has two valid instants."""
        if not all((date, time, timezone)):
            return {}
        try:
            offsets = {}
            for fold in (0, 1):
                local, _ = renderer.parse_local_datetime(date, time, timezone, fold=fold)
                offsets[fold] = local.strftime("%z")
        except ValueError:
            # Incomplete inputs and gaps are validated by the renderer.
            return {}
        if offsets[0] == offsets[1]:
            return {}
        return {key: value[:3] + ":" + value[3:] for key, value in offsets.items()}

    def _timezone_for_coordinates(self, latitude: float, longitude: float) -> str | None:
        key = (round(float(latitude), 6), round(float(longitude), 6))
        if key in self._timezone_cache:
            return self._timezone_cache[key]
        try:
            name = renderer.TimezoneFinder().timezone_at(lat=latitude, lng=longitude)
        except Exception:
            name = None
        self._timezone_cache[key] = name
        return name

    def search_locations(self, query: str, *, limit: int = 5) -> list[LocationCandidate]:
        """Search Nominatim once and return multiple candidates.

        The method intentionally does no work on every keystroke; callers
        should invoke it from an explicit Search/Resolve action.  Results are
        cached for the lifetime of this engine instance.
        """

        clean_query = " ".join(str(query or "").strip().split())
        if not clean_query:
            return []
        try:
            requested_limit = int(limit)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Location result limit must be an integer.") from exc
        if requested_limit < 1:
            raise ValidationError("Location result limit must be at least 1.")
        requested_limit = min(requested_limit, 20)
        cache_key = (_normalise_query(clean_query), requested_limit)
        cached = self._location_cache.get(cache_key)
        if cached is not None:
            return list(cached)

        try:
            if self._geocoder is None:
                from geopy.geocoders import Nominatim

                geocoder = Nominatim(user_agent=self.geocoder_user_agent)
            else:
                geocoder = self._geocoder
            results = geocoder.geocode(
                clean_query,
                exactly_one=False,
                limit=requested_limit,
                timeout=self.geocoder_timeout,
            )
        except Exception as exc:
            raise LocationError(
                "Location lookup is unavailable right now. You can enter latitude, longitude, and timezone manually.",
                details=traceback.format_exc(),
            ) from exc

        candidates: list[LocationCandidate] = []
        for result in results or []:
            try:
                latitude, longitude = _validate_coordinates(result.latitude, result.longitude)
            except ValidationError:
                continue
            raw = getattr(result, "raw", {}) or {}
            address = raw.get("address", {}) if isinstance(raw, Mapping) else {}
            display_name = str(
                getattr(result, "address", None)
                or (raw.get("display_name") if isinstance(raw, Mapping) else None)
                or clean_query
            ).strip()
            place_id = None
            if isinstance(raw, Mapping) and raw.get("place_id") is not None:
                place_id = str(raw["place_id"])
            candidates.append(
                LocationCandidate(
                    display_name=display_name,
                    latitude=latitude,
                    longitude=longitude,
                    timezone=self._timezone_for_coordinates(latitude, longitude),
                    place_id=place_id,
                    address=dict(address) if isinstance(address, Mapping) else {},
                )
            )
        self._location_cache[cache_key] = tuple(candidates)
        return candidates

    def resolve_location(
        self,
        location: str | LocationCandidate | ResolvedLocation | Mapping[str, Any] | None = None,
        *,
        query: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        timezone: str | None = None,
        display_name: str | None = None,
        candidate_index: int | None = None,
        limit: int = 5,
    ) -> ResolvedLocation:
        """Resolve a place without silently selecting an ambiguous result.

        A string query with multiple results raises
        :class:`AmbiguousLocationError` until the caller passes a candidate or
        ``candidate_index``.  Supplying coordinates plus an IANA timezone
        never contacts the network.
        """

        # Accept an event mapping as a convenience for GUI/config adapters.
        if isinstance(location, Mapping):
            event = location.get("event") if isinstance(location.get("event"), Mapping) else location
            if query is None:
                query = event.get("place") or event.get("display_place")
            if latitude is None:
                latitude = event.get("latitude")
            if longitude is None:
                longitude = event.get("longitude")
            if timezone is None:
                timezone = event.get("timezone")
            if display_name is None:
                display_name = event.get("display_place") or event.get("place")
            location = None

        if isinstance(location, ResolvedLocation):
            if latitude is None:
                latitude = location.latitude
            if longitude is None:
                longitude = location.longitude
            if timezone is None:
                timezone = location.timezone
            if display_name is None:
                display_name = location.display_name
            if query is None:
                query = location.query
            source = location.source
            place_id = location.place_id
        elif isinstance(location, LocationCandidate):
            if latitude is None:
                latitude = location.latitude
            if longitude is None:
                longitude = location.longitude
            if timezone is None:
                timezone = location.timezone
            if display_name is None:
                display_name = location.display_name
            if query is None:
                query = location.display_name
            source = location.source
            place_id = location.place_id
        else:
            source = "manual"
            place_id = None
            if isinstance(location, str) and query is None:
                query = location

        if latitude is not None or longitude is not None:
            if latitude is None or longitude is None:
                raise ValidationError("Enter both latitude and longitude, or neither.")
            latitude, longitude = _validate_coordinates(latitude, longitude)
            if timezone:
                timezone = _validate_timezone(timezone)
            else:
                timezone = self._timezone_for_coordinates(latitude, longitude)
                if not timezone:
                    raise ValidationError(
                        "Timezone could not be inferred from these coordinates. Enter an IANA timezone such as Europe/London."
                    )
            return ResolvedLocation(
                display_name=str(display_name or query or "Manual location").strip(),
                latitude=latitude,
                longitude=longitude,
                timezone=timezone,
                query=query,
                source=source,
                place_id=place_id,
            )

        clean_query = " ".join(str(query or "").strip().split())
        if not clean_query:
            raise ValidationError("Enter a place name or manual coordinates.")
        candidates = self.search_locations(clean_query, limit=limit)
        if not candidates:
            raise LocationNotFoundError(clean_query)
        if candidate_index is None and len(candidates) > 1:
            raise AmbiguousLocationError(clean_query, candidates)
        index = int(candidate_index or 0)
        if index < 0 or index >= len(candidates):
            raise ValidationError("The selected location candidate is no longer available.")
        candidate = candidates[index]
        selected_timezone = _validate_timezone(candidate.timezone) if candidate.timezone else None
        if selected_timezone is None:
            selected_timezone = self._timezone_for_coordinates(candidate.latitude, candidate.longitude)
        if not selected_timezone:
            raise ValidationError(
                "Timezone could not be inferred for this result. Confirm it manually with an IANA timezone."
            )
        return ResolvedLocation(
            display_name=candidate.display_name,
            latitude=candidate.latitude,
            longitude=candidate.longitude,
            timezone=selected_timezone,
            query=clean_query,
            source=candidate.source,
            place_id=candidate.place_id,
        )

    def confirm_location(
        self,
        candidate: LocationCandidate | ResolvedLocation | None = None,
        *,
        query: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        timezone: str | None = None,
        display_name: str | None = None,
    ) -> ResolvedLocation:
        """Validate a selected candidate or adjusted marker coordinates."""

        return self.resolve_location(
            candidate,
            query=query,
            latitude=latitude,
            longitude=longitude,
            timezone=timezone,
            display_name=display_name,
        )

    def apply_location(
        self,
        config: Mapping[str, Any],
        location: ResolvedLocation | LocationCandidate | Mapping[str, Any],
    ) -> dict[str, Any]:
        """Copy a confirmed location into a renderer-compatible config."""

        resolved = self.resolve_location(location)
        result = _copy_mapping(config)
        event = result.setdefault("event", {})
        if not isinstance(event, dict):
            raise ValidationError("event must be a mapping.")
        event.update(resolved.as_event_fields())
        return result

    def resolve_config(self, config: Mapping[str, Any]) -> dict[str, Any]:
        """Expose v1.2 config resolution through the stable API."""

        cfg = self._prepare_config(config)
        try:
            return renderer.resolve_config(cfg)
        except ValueError as exc:
            raise ValidationError(str(exc), details=traceback.format_exc()) from exc
        except StarMapError:
            raise
        except Exception as exc:
            raise RenderError("The event configuration could not be resolved.", details=traceback.format_exc()) from exc

    def _prepare_config(
        self,
        config: Mapping[str, Any] | str | os.PathLike[str],
        *,
        output_directory: str | os.PathLike[str] | None = None,
    ) -> dict[str, Any]:
        source_directory: Path | None = None
        if isinstance(config, (str, os.PathLike)):
            source_path = Path(config).expanduser().resolve()
            cfg = self.load_project(source_path)
            source_directory = source_path.parent
        elif isinstance(config, Mapping):
            cfg = _copy_mapping(config)
        else:
            raise ValidationError("A mapping or .starmap project path is required.")
        data = cfg.setdefault("data", {})
        if not isinstance(data, dict):
            raise ValidationError("data must be a mapping.")
        output_cfg = cfg.setdefault("output", {})
        if not isinstance(output_cfg, dict):
            raise ValidationError("output must be a mapping.")
        if self.cache_directory is not None and not data.get("cache_directory"):
            data["cache_directory"] = str(self.cache_directory)
        if output_directory is not None:
            destination = Path(output_directory).expanduser()
            if not destination.is_absolute():
                destination = (self.project_root / destination).resolve()
            output_cfg["directory"] = str(destination)
        elif source_directory is not None and output_cfg.get("directory"):
            configured = Path(str(output_cfg["directory"])).expanduser()
            if not configured.is_absolute():
                output_cfg["directory"] = str((source_directory / configured).resolve())
        elif self.output_directory is not None and not output_cfg.get("directory"):
            output_cfg["directory"] = str(self.output_directory)
        return cfg

    def _result_from_output(
        self,
        output_dir: Path,
        *,
        formats: Iterable[str] = SUPPORTED_EXPORT_FORMATS,
    ) -> RenderResult:
        selected = tuple(dict.fromkeys(str(item).lower().lstrip(".") for item in formats))
        paths: dict[str, Path] = {}
        file_names = {"pdf": "star-map-print.pdf", "svg": "star-map.svg", "png": "star-map-preview.png"}
        for fmt in selected:
            if fmt not in SUPPORTED_EXPORT_FORMATS:
                raise ExportError(f"Unsupported export format “{fmt}”. Choose PDF, SVG, or PNG.")
            path = output_dir / file_names[fmt]
            if not path.exists():
                raise ExportError(f"The {fmt.upper()} export was not created.")
            paths[fmt] = path
        resolved_path = output_dir / "resolved-config.yaml"
        metadata_path = output_dir / "metadata.json"
        resolved = None
        metadata = None
        try:
            if resolved_path.exists():
                resolved = renderer.load_yaml(resolved_path)
            if metadata_path.exists():
                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except Exception:
            # Artifacts remain usable even if optional metadata inspection
            # fails; the renderer already wrote its own files.
            resolved = None
            metadata = None
        return RenderResult(output_dir=output_dir, files=paths, resolved_config=resolved, metadata=metadata)

    def _render_all(
        self,
        config: Mapping[str, Any] | str | os.PathLike[str],
        *,
        output_directory: str | os.PathLike[str] | None = None,
    ) -> tuple[dict[str, Any], Path]:
        cfg = self._prepare_config(config, output_directory=output_directory)
        destination_value = (cfg.get("output") or {}).get("directory") or "./output"
        destination = Path(str(destination_value)).expanduser()
        if not destination.is_absolute():
            destination = (self.project_root / destination).resolve()
        # renderer.render resolves relative output paths against config_path;
        # passing an absolute destination makes this boundary deterministic.
        cfg.setdefault("output", {})["directory"] = str(destination)
        config_path = self.project_root / "time-place-star-map-engine-config.yaml"
        with self._global_render_lock, self._render_lock:
            try:
                renderer.render(cfg, config_path)
            except StarMapError:
                raise
            except ValueError as exc:
                raise ValidationError(str(exc), details=traceback.format_exc()) from exc
            except (FileNotFoundError, OSError, RuntimeError) as exc:
                raise RenderError(
                    "The sky could not be rendered. Check the astronomy cache or network connection.",
                    details=traceback.format_exc(),
                ) from exc
            except Exception as exc:
                raise RenderError(
                    "The sky could not be rendered. See technical details for the original error.",
                    details=traceback.format_exc(),
                ) from exc
        return cfg, destination

    def generate_preview(
        self,
        config: Mapping[str, Any] | str | os.PathLike[str],
        *,
        output_directory: str | os.PathLike[str] | None = None,
    ) -> PreviewResult:
        """Render and return an SVG-first preview result.

        The existing renderer writes the PDF and PNG alongside the SVG for
        compatibility.  The GUI only embeds ``svg_path`` during this step;
        other formats are exposed on demand through :meth:`export`.
        """

        _, destination = self._render_all(config, output_directory=output_directory)
        return self._result_from_output(destination)

    # A concise alias is convenient for small integrations.
    preview = generate_preview

    def export(
        self,
        config: Mapping[str, Any] | str | os.PathLike[str],
        formats: Sequence[str] | str = SUPPORTED_EXPORT_FORMATS,
        *,
        output_directory: str | os.PathLike[str] | None = None,
    ) -> ExportResult:
        """Render once and return only the requested PDF/SVG/PNG artifacts."""

        if isinstance(formats, str):
            requested = (formats,)
        else:
            requested = tuple(formats)
        normalised = tuple(dict.fromkeys(str(item).lower().lstrip(".") for item in requested))
        if not normalised:
            raise ExportError("Choose at least one export format.")
        unknown = [item for item in normalised if item not in SUPPORTED_EXPORT_FORMATS]
        if unknown:
            raise ExportError(
                f"Unsupported export format(s): {', '.join(unknown)}. Choose PDF, SVG, or PNG."
            )
        _, destination = self._render_all(config, output_directory=output_directory)
        return self._result_from_output(destination, formats=normalised)

    def save_project(
        self,
        config: Mapping[str, Any],
        path: str | os.PathLike[str],
    ) -> Path:
        """Write a human-readable YAML ``.starmap`` project atomically."""

        destination = Path(path).expanduser()
        if destination.suffix.lower() != ".starmap":
            destination = destination.with_suffix(".starmap")
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            project_config = _copy_mapping(config)
            # Persist an explicit preset so a newly saved modern config keeps
            # its framed default on the next open.  A raw ``poster`` mapping
            # identifies the pre-preset release and remains archive-styled.
            if not str(project_config.get("style_preset") or "").strip():
                project_config["style_preset"] = (
                    "archive" if "poster" in project_config else DEFAULT_STYLE_PRESET
                )
            else:
                project_config["style_preset"] = normalise_style_preset(
                    project_config["style_preset"], default="archive"
                )
            document = ProjectDocument(config=project_config)
            payload = yaml.safe_dump(document.as_dict(), allow_unicode=True, sort_keys=False)
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=destination.parent, prefix=f".{destination.name}.", suffix=".tmp", delete=False
            ) as handle:
                temporary = Path(handle.name)
                handle.write(payload)
            temporary.replace(destination)
        except Exception as exc:
            try:
                if "temporary" in locals() and temporary.exists():
                    temporary.unlink()
            except OSError:
                pass
            raise ProjectFileError(
                f"Could not save project “{destination.name}”.", details=traceback.format_exc()
            ) from exc
        return destination

    def load_project(self, path: str | os.PathLike[str]) -> dict[str, Any]:
        """Read either a v1.3 wrapper or a raw v1.2 YAML config."""

        source = Path(path).expanduser()
        if not source.exists():
            raise ProjectFileError(f"Project file “{source.name}” does not exist.")
        try:
            payload = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            raise ProjectFileError(f"Could not read project “{source.name}”.", details=traceback.format_exc()) from exc
        if not isinstance(payload, Mapping):
            raise ProjectFileError("A .starmap file must contain a YAML mapping.")
        if payload.get("format") in (None, PROJECT_FORMAT):
            config = payload.get("config") if "config" in payload else payload
        else:
            raise ProjectFileError(f"Unsupported project format “{payload.get('format')}”.")
        if not isinstance(config, Mapping):
            raise ProjectFileError("The .starmap file does not contain a config mapping.")
        project_config = _copy_mapping(config)
        # Files from before the preset selector represented the original
        # museum/archive treatment.  Annotate them without rewriting their
        # raw visual mapping; custom saved visuals must remain intact.
        project_config["style_preset"] = normalise_style_preset(
            project_config.get("style_preset"), default="archive"
        )
        return project_config

    def new_project(self) -> dict[str, Any]:
        """Return the maintained public example as a safe starter config."""

        example = self.project_root / "examples" / "example-config.yaml"
        try:
            return self.apply_style_preset(renderer.load_yaml(example), DEFAULT_STYLE_PRESET)
        except Exception as exc:
            raise ProjectFileError("The example project could not be loaded.", details=traceback.format_exc()) from exc


__all__ = [
    "DEFAULT_STYLE_PRESET",
    "PROJECT_FORMAT",
    "STYLE_PRESETS",
    "STYLE_PRESET_LABELS",
    "SUPPORTED_EXPORT_FORMATS",
    "StarMapEngine",
    "normalise_style_preset",
]
