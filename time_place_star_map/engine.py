"""Location resolution shared by the studio and the file exporter."""

from __future__ import annotations

import copy
import threading
import traceback
from typing import Any, Mapping
from zoneinfo import ZoneInfo

from . import __version__
from . import astronomy as renderer
from .cities import search_offline_cities
from .errors import (
    AmbiguousLocationError,
    LocationError,
    LocationNotFoundError,
    ValidationError,
)
from .models import LocationCandidate, ResolvedLocation


def _copy_mapping(value: Mapping[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(dict(value))


def _normalise_query(value: str) -> str:
    return " ".join(str(value).strip().split()).casefold()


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
    _global_render_lock = threading.RLock()

    def __init__(
        self,
        *,
        geocoder_user_agent=f"time-place-star-map/{__version__}",
        geocoder_timeout=15,
        geocoder=None,
    ):
        self.geocoder_user_agent = geocoder_user_agent
        self.geocoder_timeout = int(geocoder_timeout)
        self._geocoder = geocoder
        self._location_cache: dict[tuple[str, int, str], tuple[LocationCandidate, ...]] = {}
        self._timezone_cache: dict[tuple[float, float], str | None] = {}

    def clear_caches(self) -> None:
        """Clear session location data and shared sky projections without touching disk data."""

        self._location_cache.clear()
        self._timezone_cache.clear()
        from .artwork import clear_texture_cache, projected_sky

        with self._global_render_lock:
            projected_sky.cache_clear()
            clear_texture_cache()

    @staticmethod
    def repeated_time_offsets(date: str, time: str, timezone: str) -> dict[int, str]:
        """Offer both UTC offsets only when a wall time has two valid instants."""
        if not all((date, time, timezone)):
            return {}
        try:
            offsets = {}
            for fold in (0, 1):
                local, _ = renderer.parse_local_datetime(
                    date, time, timezone, fold=fold
                )
                offsets[fold] = local.strftime("%z")
        except ValueError:
            # Incomplete inputs and gaps are validated by the renderer.
            return {}
        if offsets[0] == offsets[1]:
            return {}
        return {key: value[:3] + ":" + value[3:] for key, value in offsets.items()}

    def _timezone_for_coordinates(
        self, latitude: float, longitude: float
    ) -> str | None:
        key = (round(float(latitude), 6), round(float(longitude), 6))
        if key in self._timezone_cache:
            return self._timezone_cache[key]
        try:
            name = renderer.TimezoneFinder().timezone_at(lat=latitude, lng=longitude)
        except Exception:
            name = None
        self._timezone_cache[key] = name
        return name

    def search_locations(
        self, query: str, *, limit: int = 5, mode: str = "offline"
    ) -> list[LocationCandidate]:
        """Search offline common cities first; only contact Nominatim when allowed.

        Modes:
        - ``offline``: local built-in city gazetteer only (never contacts network).
        - ``online``: Nominatim only (explicit user-initiated online lookup).
        - ``auto``: legacy alias for offline. A miss never authorizes a network request.
        """

        if mode not in ("auto", "offline", "online"):
            raise ValidationError("Location search mode must be auto, offline, or online.")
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
        cache_key = (_normalise_query(clean_query), requested_limit, mode)
        cached = self._location_cache.get(cache_key)
        if cached is not None:
            return list(cached)

        if mode in ("auto", "offline"):
            offline_hits = search_offline_cities(clean_query, limit=requested_limit)
            self._location_cache[cache_key] = tuple(offline_hits)
            return list(offline_hits)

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
                latitude, longitude = _validate_coordinates(
                    result.latitude, result.longitude
                )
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
        location: str
        | LocationCandidate
        | ResolvedLocation
        | Mapping[str, Any]
        | None = None,
        *,
        query: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        timezone: str | None = None,
        display_name: str | None = None,
        candidate_index: int | None = None,
        mode: str = "offline",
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
            event = (
                location.get("event")
                if isinstance(location.get("event"), Mapping)
                else location
            )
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
        candidates = self.search_locations(clean_query, limit=limit, mode=mode)
        if not candidates:
            raise LocationNotFoundError(clean_query)
        if candidate_index is None and len(candidates) > 1:
            raise AmbiguousLocationError(clean_query, candidates)
        index = int(candidate_index or 0)
        if index < 0 or index >= len(candidates):
            raise ValidationError(
                "The selected location candidate is no longer available."
            )
        candidate = candidates[index]
        selected_timezone = (
            _validate_timezone(candidate.timezone) if candidate.timezone else None
        )
        if selected_timezone is None:
            selected_timezone = self._timezone_for_coordinates(
                candidate.latitude, candidate.longitude
            )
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
