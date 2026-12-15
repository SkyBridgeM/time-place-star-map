"""Place search results and confirmed observations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class LocationCandidate:
    """One geocoder result shown to a user before it is confirmed."""

    display_name: str
    latitude: float
    longitude: float
    timezone: str | None = None
    place_id: str | None = None
    address: Mapping[str, Any] = field(default_factory=dict)
    source: str = "Nominatim"

    @property
    def name(self) -> str:
        """A short compatibility alias for callers that prefer ``name``."""

        return self.display_name

    @property
    def label(self) -> str:
        """The compact label used by the GUI candidate list."""

        return self.display_name

    def as_dict(self) -> dict[str, Any]:
        return {
            "display_name": self.display_name,
            "latitude": float(self.latitude),
            "longitude": float(self.longitude),
            "timezone": self.timezone,
            "place_id": self.place_id,
            "address": dict(self.address),
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "LocationCandidate":
        return cls(
            display_name=str(value.get("display_name") or value.get("name") or ""),
            latitude=float(value["latitude"]),
            longitude=float(value["longitude"]),
            timezone=(str(value["timezone"]) if value.get("timezone") else None),
            place_id=(str(value["place_id"]) if value.get("place_id") else None),
            address=dict(value.get("address") or {}),
            source=str(value.get("source") or "Nominatim"),
        )


@dataclass(frozen=True)
class ResolvedLocation:
    """A confirmed location ready to be copied into an event config."""

    display_name: str
    latitude: float
    longitude: float
    timezone: str
    query: str | None = None
    source: str = "manual"
    place_id: str | None = None

    @property
    def display_place(self) -> str:
        return self.display_name

    @property
    def name(self) -> str:
        return self.display_name

    def as_dict(self) -> dict[str, Any]:
        return {
            "display_name": self.display_name,
            "display_place": self.display_name,
            "latitude": float(self.latitude),
            "longitude": float(self.longitude),
            "timezone": self.timezone,
            "query": self.query,
            "source": self.source,
            "place_id": self.place_id,
        }

    def as_event_fields(self) -> dict[str, Any]:
        """Return the fields expected by the Studio event schema."""

        return {
            "place": self.display_name,
            "display_place": self.display_name,
            "latitude": float(self.latitude),
            "longitude": float(self.longitude),
            "timezone": self.timezone,
        }
