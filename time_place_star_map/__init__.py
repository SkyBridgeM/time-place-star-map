"""Public package for the Time & Place Star Map local release."""

from __future__ import annotations

__version__ = "1.4.1"
VERSION = __version__

from .engine import StarMapEngine
from .errors import (
    AmbiguousLocationError,
    ExportError,
    GUIUnavailableError,
    LocationError,
    LocationNotFoundError,
    ProjectFileError,
    RenderError,
    StarMapError,
    TimeResolutionError,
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

__all__ = [
    "AmbiguousLocationError",
    "ExportError",
    "ExportResult",
    "GUIUnavailableError",
    "LocationCandidate",
    "LocationError",
    "LocationNotFoundError",
    "PreviewResult",
    "ProjectDocument",
    "ProjectFileError",
    "RenderError",
    "RenderResult",
    "ResolvedLocation",
    "StarMapEngine",
    "StarMapError",
    "TimeResolutionError",
    "ValidationError",
    "VERSION",
    "__version__",
]
