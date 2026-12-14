"""Small, serialisable data models for the public star-map API.

The renderer deliberately remains in :mod:`scripts.render_star_map` for
backwards compatibility.  These models are the stable boundary used by the
local GUI and by applications embedding the engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Mapping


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
        """Return the fields expected by the v1.2 renderer event schema."""

        return {
            "place": self.display_name,
            "display_place": self.display_name,
            "latitude": float(self.latitude),
            "longitude": float(self.longitude),
            "timezone": self.timezone,
        }


@dataclass
class RenderResult:
    """Paths and resolved data returned by a preview or export operation."""

    output_dir: Path
    files: dict[str, Path]
    resolved_config: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        self.output_dir = Path(self.output_dir)
        self.files = {str(key): Path(value) for key, value in self.files.items()}

    @property
    def svg_path(self) -> Path | None:
        return self.files.get("svg")

    @property
    def pdf_path(self) -> Path | None:
        return self.files.get("pdf")

    @property
    def png_path(self) -> Path | None:
        return self.files.get("png")

    @property
    def path(self) -> Path | None:
        """Primary artifact path; SVG is authoritative for previews."""

        return self.svg_path or self.pdf_path or self.png_path

    @property
    def outputs(self) -> dict[str, Path]:
        """Compatibility alias for integrations that call artifacts outputs."""

        return dict(self.files)

    def __getitem__(self, key: str) -> Path:
        return self.files[key]

    def get(self, key: str, default: Path | None = None) -> Path | None:
        return self.files.get(key, default)

    def __contains__(self, key: object) -> bool:
        return key in self.files

    def __iter__(self) -> Iterator[str]:
        return iter(self.files)

    def __fspath__(self) -> str:
        """Permit ``Path(result)`` to use the authoritative SVG artifact."""

        if self.path is None:
            raise TypeError("Render result has no output path")
        return str(self.path)

    def as_dict(self) -> dict[str, Any]:
        return {
            "output_dir": str(self.output_dir),
            "files": {key: str(value) for key, value in self.files.items()},
            "resolved_config": self.resolved_config,
            "metadata": self.metadata,
        }


# Descriptive aliases keep the API self-documenting while preserving one
# implementation for callers that use either spelling.
PreviewResult = RenderResult
ExportResult = RenderResult


@dataclass(frozen=True)
class ProjectDocument:
    """Human-readable ``.starmap`` project wrapper."""

    config: Mapping[str, Any]
    format: str = "time-place-star-map"
    version: str = "1.4.0"
    schema_version: str = "1.3.0"

    def as_dict(self) -> dict[str, Any]:
        return {
            "format": self.format,
            "version": self.version,
            "schema_version": self.schema_version,
            "config": dict(self.config),
        }


__all__ = [
    "ExportResult",
    "LocationCandidate",
    "PreviewResult",
    "ProjectDocument",
    "RenderResult",
    "ResolvedLocation",
]
