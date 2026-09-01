"""Public, user-facing exception types for the star-map engine."""

from __future__ import annotations

from typing import Any, Iterable


class StarMapError(RuntimeError):
    """Base class for expected engine failures.

    The GUI catches this family and presents ``user_message`` instead of a
    traceback.  The original exception is still available in ``__cause__``
    for a technical-details panel or application logging.
    """

    default_message = "The star map could not be completed."

    def __init__(self, message: str | None = None, *, details: str | None = None) -> None:
        self.user_message = message or self.default_message
        self.details = details
        super().__init__(self.user_message)


class ValidationError(StarMapError, ValueError):
    """The supplied event or print configuration is invalid."""


class LocationError(StarMapError):
    """Base class for location resolution failures."""


class LocationNotFoundError(LocationError):
    """No geocoder result matched the requested place."""

    default_message = "No matching place was found. Check the spelling or enter coordinates manually."

    def __init__(self, query: str, *, details: str | None = None) -> None:
        self.query = query
        super().__init__(f'No place matched “{query}”. Check the spelling or enter coordinates manually.', details=details)


class AmbiguousLocationError(LocationError):
    """Several geocoder results need an explicit user choice."""

    default_message = "Several places matched. Choose a location before continuing."

    def __init__(self, query: str, candidates: Iterable[Any], *, details: str | None = None) -> None:
        self.query = query
        self.candidates = tuple(candidates)
        super().__init__("Several places matched. Choose a location before continuing.", details=details)


class TimeResolutionError(ValidationError):
    """A local civil time cannot be safely converted to UTC."""


class RenderError(StarMapError):
    """Astronomy calculation or renderer failure."""

    default_message = "The sky could not be rendered. Check the event and data cache."


class ExportError(StarMapError):
    """An export operation failed after or during rendering."""

    default_message = "The selected file could not be exported."


class ProjectFileError(StarMapError):
    """A human-readable .starmap project could not be read or written."""

    default_message = "The project file could not be opened."


class GUIUnavailableError(StarMapError):
    """NiceGUI is not installed in the selected environment."""

    default_message = "The local GUI dependency is not installed. Install requirements-gui.txt and try again."


__all__ = [
    "AmbiguousLocationError",
    "ExportError",
    "GUIUnavailableError",
    "LocationError",
    "LocationNotFoundError",
    "ProjectFileError",
    "RenderError",
    "StarMapError",
    "TimeResolutionError",
    "ValidationError",
]
