"""Friendly launcher for the optional local NiceGUI application.

The launcher intentionally checks the environment without installing anything.
Setup scripts perform the one-time install; every later start is just
``python launch.py`` (or the platform shortcut next to this file).
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Iterable


MIN_PYTHON = (3, 12)

# These modules cover the GUI layer and the core imports reached while the
# application is constructed. Keep this list small and report package names
# rather than exposing an import traceback to a first-time user.
GUI_DEPENDENCIES: tuple[tuple[str, str], ...] = (
    ("nicegui", "NiceGUI"),
    ("yaml", "PyYAML"),
    ("skyfield", "Skyfield"),
    ("numpy", "NumPy"),
    ("pandas", "pandas"),
    ("matplotlib", "Matplotlib"),
    ("geopy", "geopy"),
    ("timezonefinder", "timezonefinder"),
    ("fontTools", "fonttools"),
    ("pypdf", "pypdf"),
    ("skia", "skia-python"),
    ("PIL", "Pillow"),
)


def python_version_error(version: tuple[int, ...] | None = None) -> str | None:
    """Return a concise unsupported-Python message, if applicable."""

    current = tuple(version or sys.version_info[:2])
    if current < MIN_PYTHON:
        return f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer is required (found {current[0]}.{current[1]})."
    return None


def missing_dependencies(
    dependencies: Iterable[tuple[str, str]] = GUI_DEPENDENCIES,
) -> list[str]:
    """Return display names for modules unavailable in the active interpreter."""

    return [display_name for module_name, display_name in dependencies if importlib.util.find_spec(module_name) is None]


def check_environment() -> list[str]:
    """Return short, user-facing environment problems without side effects."""

    problems: list[str] = []
    version_error = python_version_error()
    if version_error:
        problems.append(version_error)
    missing = missing_dependencies()
    if missing:
        problems.append("Missing GUI dependencies: " + ", ".join(missing))
    return problems


def main(argv: list[str] | None = None) -> int:
    problems = check_environment()
    if problems:
        print("Time & Place Star Map cannot start yet.")
        for problem in problems:
            print(f"- {problem}")
        print("Run the Setup launcher once, or install requirements-gui.txt in this environment.")
        return 1

    try:
        from app import main as app_main

        return int(app_main(argv))
    except KeyboardInterrupt:
        # Ctrl-C is the normal way to stop the foreground local server. Keep
        # the one-click launcher quiet and avoid a misleading traceback.
        return 0
    except Exception as error:  # pragma: no cover - defensive first-run boundary
        print(f"Time & Place Star Map could not start: {error}")
        print("Check the environment and try Setup again if this is the first run.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
