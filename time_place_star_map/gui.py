"""NiceGUI application for the local Time & Place Star Map release.

The page is deliberately a thin client of :class:`StarMapEngine`: it owns
input state and presentation only.  It never imports the astronomy renderer or
reimplements geocoding, timezone, print, or export rules.
"""

from __future__ import annotations

import asyncio
import base64
import copy
import html
import os
import tempfile
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping

from .engine import (
    DEFAULT_STYLE_PRESET,
    STYLE_PRESET_LABELS,
    SUPPORTED_EXPORT_FORMATS,
    StarMapEngine,
    normalise_style_preset,
)
from .errors import (
    GUIUnavailableError,
    StarMapError,
)
from .print_options import PAPER_LABELS, PAPER_MM, PALETTES, apply_inks, visual_inks
from .models import LocationCandidate, RenderResult, ResolvedLocation

try:  # Keep core/CLI imports usable without the optional GUI dependency.
    from nicegui import app, run, ui

    NICEGUI_AVAILABLE = True
except ImportError:  # pragma: no cover - depends on selected environment
    app = None  # type: ignore[assignment]
    run = None  # type: ignore[assignment]
    ui = None  # type: ignore[assignment]
    NICEGUI_AVAILABLE = False


APP_TITLE = "TIME & PLACE STAR MAP"
_PAGE_REGISTERED = False
_PAPER_DIMENSIONS_MM = {k.lower(): v for k, v in PAPER_MM.items()}


@dataclass
class _GUIState:
    engine: StarMapEngine
    config: dict[str, Any] | None = None
    location: ResolvedLocation | None = None
    candidates: list[LocationCandidate] = field(default_factory=list)
    pending_candidate: LocationCandidate | ResolvedLocation | None = None
    result: RenderResult | None = None
    project_path: Path | None = None
    zoom: float = 1.0
    busy: bool = False
    technical_details: str = ""
    dirty: bool = False
    unsaved: bool = False
    custom_label: bool = False
    suppress_dirty: bool = False
    style_preset: str = DEFAULT_STYLE_PRESET
    # Form edits and page transitions advance this revision.  A renderer may
    # continue in a worker after the page has changed, so its completion must
    # prove that it still belongs to the current form state before it can be
    # committed to the page.
    input_revision: int = 0
    _preview_sequence: int = 0
    _active_preview: int | None = None
    _transition_in_flight: bool = False
    # Every browser client receives its own workspace. Rendered artifacts are
    # intentionally ephemeral until the user explicitly downloads them;
    # project files never need to know this implementation detail.
    render_workspace: Any = field(
        default_factory=lambda: tempfile.TemporaryDirectory(prefix="time-place-star-map-")
    )

    @property
    def render_directory(self) -> Path:
        """Return this page's isolated directory for preview artifacts."""

        if self.render_workspace is None:
            raise RuntimeError("The page render workspace has already been cleaned up.")
        return Path(self.render_workspace.name)

    def cleanup(self, *_: Any) -> None:
        """Remove this page's temporary render workspace exactly once."""

        workspace, self.render_workspace = self.render_workspace, None
        if workspace is not None:
            workspace.cleanup()

    def invalidate_preview(self) -> int:
        """Mark the rendered result stale after any form edit."""

        self.input_revision += 1
        self.dirty = True
        # Keeping a stale RenderResult around makes it too easy for a future
        # callback to export it accidentally.  The files remain on disk, but
        # the current form has no exportable result until Generate succeeds.
        self.result = None
        return self.input_revision

    def begin_preview(self) -> tuple[int, int] | None:
        """Reserve one preview request and snapshot the current input revision.

        NiceGUI disables the Generate button while a render is running, but a
        queued click can still reach the callback.  Refusing a second active
        request keeps the page's busy state and output files one-to-one.
        """

        if self._active_preview is not None:
            return None
        self._preview_sequence += 1
        token = self._preview_sequence
        self._active_preview = token
        return token, self.input_revision

    def preview_request_is_current(self, token: int, revision: int) -> bool:
        """Return whether a worker completion may update this page."""

        return self._active_preview == token and self.input_revision == revision

    def commit_preview(
        self,
        token: int,
        revision: int,
        config: dict[str, Any],
        result: RenderResult,
    ) -> bool:
        """Commit a render only when its request still matches the form."""

        if not self.preview_request_is_current(token, revision):
            return False
        self.config = config
        self.result = result
        self.dirty = False
        return True

    def finish_preview(self, token: int) -> bool:
        """Release a request if it is still the active worker."""

        if self._active_preview != token:
            return False
        self._active_preview = None
        return True

    @property
    def preview_in_flight(self) -> bool:
        return self._active_preview is not None

    def begin_transition(self) -> bool:
        """Reserve a page transition such as Open until its await completes."""

        if self._transition_in_flight:
            return False
        self._transition_in_flight = True
        return True

    def finish_transition(self) -> None:
        """Release the current page transition."""

        self._transition_in_flight = False

    @property
    def transition_in_flight(self) -> bool:
        return self._transition_in_flight

    def clear_location(self) -> None:
        """Drop a confirmed location and all candidate state."""

        self.location = None
        self.pending_candidate = None
        self.candidates.clear()

    @property
    def preview_is_current(self) -> bool:
        return self.result is not None and not self.dirty


def _require_nicegui() -> None:
    if not NICEGUI_AVAILABLE:
        raise GUIUnavailableError(
            "NiceGUI is not installed. Install the optional GUI dependencies with “python -m pip install -r requirements-gui.txt”."
        )


async def _io_bound(function: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Run the blocking renderer/geocoder away from NiceGUI's event loop."""

    if run is not None and hasattr(run, "io_bound"):
        return await run.io_bound(function, *args, **kwargs)
    return await asyncio.to_thread(function, *args, **kwargs)


def _error_message(error: BaseException) -> tuple[str, str]:
    if isinstance(error, StarMapError):
        return error.user_message, error.details or ""
    if isinstance(error, ValueError):
        return str(error) or "Please check the highlighted values.", ""
    return "Something went wrong. See technical details for the original error.", traceback.format_exc()


def _missing_gui_inputs(
    date: Any,
    time: Any,
    place: Any,
    location: ResolvedLocation | None,
) -> list[str]:
    """Return friendly, ordered validation messages for the Generate action.

    The GUI deliberately validates before geocoding or rendering. A typed
    place is not sufficient: it must have been confirmed so that coordinates
    and timezone are explicit and reproducible.
    """

    missing: list[str] = []
    if not str(date or "").strip():
        missing.append("Choose a date")
    if not str(time or "").strip():
        missing.append("Choose a local time")
    if not str(place or "").strip() or location is None:
        missing.append("Enter and confirm a place")
    return missing


def _canonical_gui_config(config: Mapping[str, Any]) -> dict[str, Any]:
    """Copy a config while keeping page-managed output paths out of it.

    Preview files live in a per-page temporary directory supplied separately
    to :meth:`StarMapEngine.generate_preview`. Persisting that path would make
    a .starmap file point at a deleted workspace, so GUI state and saves carry
    no ``output`` section. CLI/Engine callers retain their existing behavior.
    """

    result = copy.deepcopy(dict(config))
    result.pop("output", None)
    return result


def _preview_artifact(result: RenderResult | None, fmt: str) -> Path:
    """Validate and return an already-rendered artifact for direct download."""

    normalized = str(fmt or "").lower().lstrip(".")
    if normalized not in SUPPORTED_EXPORT_FORMATS:
        raise StarMapError(f"Unsupported export format “{normalized}”. Choose PDF, SVG, or PNG.")
    if result is None:
        raise StarMapError("Generate a fresh preview before exporting.")
    path = result.files.get(normalized)
    if path is None or not path.is_file():
        raise StarMapError(
            f"The {normalized.upper()} preview file is missing. Generate a fresh preview again."
        )
    return path


def _event_from_config(config: Mapping[str, Any] | None) -> Mapping[str, Any]:
    value = (config or {}).get("event") if isinstance(config, Mapping) else {}
    return value if isinstance(value, Mapping) else {}


def _safe_float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _style_control_values(
    engine: StarMapEngine,
    preset: Any,
    *,
    fallback: Mapping[str, Any] | None = None,
) -> dict[str, bool]:
    """Map renderer preset defaults to the GUI's visible switches."""

    selected = normalise_style_preset(preset)
    raw = engine.style_preset_defaults(selected)
    visual = raw.get("visual") if isinstance(raw, Mapping) and isinstance(raw.get("visual"), Mapping) else raw
    visual = visual if isinstance(visual, Mapping) else {}
    source = fallback if isinstance(fallback, Mapping) else {}

    def bool_value(section: str, key: str, default: bool) -> bool:
        group = visual.get(section)
        if isinstance(group, Mapping) and key in group:
            return bool(group[key])
        fallback_group = source.get(section)
        if isinstance(fallback_group, Mapping) and key in fallback_group:
            return bool(fallback_group[key])
        return default

    border = visual.get("border")
    border_enabled = bool(border.get("enabled")) if isinstance(border, Mapping) and "enabled" in border else None
    if border_enabled is None:
        fallback_border = source.get("border")
        border_enabled = bool(fallback_border.get("enabled")) if isinstance(fallback_border, Mapping) and "enabled" in fallback_border else True
    return {
        "show_border": border_enabled,
        "show_constellation_lines": bool_value("constellations", "lines", True),
        "show_constellation_names": bool_value("constellations", "labels", True),
        "show_star_names": bool_value("bright_star_labels", "enabled", True),
        "show_planet_labels": bool_value("planets", "labels", True),
        "show_moon": bool_value("planets", "show_moon", True),
        "show_sun": bool_value("planets", "show_sun", False),
    }


def _form_values_from_config(
    config: Mapping[str, Any],
    *,
    custom_size_fallback: tuple[str, str] | None = None,
    style_defaults: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract every editable GUI value from a renderer config.

    Keeping this as a small pure helper makes Open/New use the same mapping
    and gives the smoke tests a direct way to guard against partial restores.
    ``custom_size_fallback`` is used only for the maintained starter project;
    opening a malformed custom project preserves missing values as blanks.
    """

    event = _event_from_config(config)
    display = config.get("display_metadata") if isinstance(config, Mapping) else {}
    display = display if isinstance(display, Mapping) else {}
    print_cfg = config.get("print") if isinstance(config, Mapping) else {}
    print_cfg = print_cfg if isinstance(print_cfg, Mapping) else {}
    style_preset = normalise_style_preset(config.get("style_preset"), default="archive")
    if style_defaults is None:
        # This helper is also used directly by integrations/tests.  Asking the
        # engine for visual defaults is local and event-free, unlike rendering.
        style_defaults = StarMapEngine().style_preset_defaults(style_preset)
    style_defaults = style_defaults if isinstance(style_defaults, Mapping) else {}
    visual = config.get("visual") if isinstance(config, Mapping) else {}
    visual = visual if isinstance(visual, Mapping) else {}
    preset_constellations = style_defaults.get("constellations") if isinstance(style_defaults.get("constellations"), Mapping) else {}
    preset_bright_stars = style_defaults.get("bright_star_labels") if isinstance(style_defaults.get("bright_star_labels"), Mapping) else {}
    preset_planets = style_defaults.get("planets") if isinstance(style_defaults.get("planets"), Mapping) else {}
    preset_border = style_defaults.get("border") if isinstance(style_defaults.get("border"), Mapping) else {}
    constellations = visual.get("constellations") if isinstance(visual.get("constellations"), Mapping) else preset_constellations
    bright_stars = visual.get("bright_star_labels") if isinstance(visual.get("bright_star_labels"), Mapping) else preset_bright_stars
    planets = visual.get("planets") if isinstance(visual.get("planets"), Mapping) else preset_planets
    border = visual.get("border") if isinstance(visual.get("border"), Mapping) else preset_border

    width = print_cfg.get("width_mm")
    height = print_cfg.get("height_mm")
    if custom_size_fallback and width in (None, ""):
        width = custom_size_fallback[0]
    if custom_size_fallback and height in (None, ""):
        height = custom_size_fallback[1]

    if "title" not in display:
        title = "NIGHT SKY"
    elif display.get("title") is None:
        title = ""
    else:
        title = str(display.get("title") or "")
    return {
        "time_precision": str(event.get("time_precision") or "exact").strip().lower(),
        "date": str(event.get("date") or ""),
        "time": str(event.get("time") or ""),
        # ``place`` is the searched/confirmed computational name.  The print
        # label is separate so changing it never invalidates coordinates.
        "place": str(event.get("place") or event.get("display_place") or ""),
        "display_place": str(event.get("display_place") or event.get("place") or ""),
        "title": title,
        "style_preset": style_preset,
        "paper_size": str(print_cfg.get("paper_size") or "a4").lower(),
        "width_mm": "" if width in (None, "") else str(width),
        "height_mm": "" if height in (None, "") else str(height),
        "bleed_mm": str(print_cfg.get("bleed_mm") if print_cfg.get("bleed_mm") is not None else "0"),
        "dpi": str(print_cfg.get("dpi") if print_cfg.get("dpi") is not None else "300"),
        "crop_marks": bool(print_cfg.get("crop_marks", False)),
        "custom_message": str(display.get("custom_message") or ""),
        "show_constellation_lines": bool(constellations.get("lines", preset_constellations.get("lines", True))),
        "show_constellation_names": bool(constellations.get("labels", preset_constellations.get("labels", True))),
        "show_star_names": bool(bright_stars.get("enabled", preset_bright_stars.get("enabled", True))),
        "show_planet_labels": bool(planets.get("labels", preset_planets.get("labels", True))),
        "show_moon": bool(planets.get("show_moon", preset_planets.get("show_moon", True))),
        "show_sun": bool(planets.get("show_sun", preset_planets.get("show_sun", False))),
        "show_border": bool(border.get("enabled", preset_border.get("enabled", True))),
        "show_coordinates": bool(display.get("show_coordinates", False)),
        "show_timezone": bool(display.get("show_timezone", False)),
        "show_cardinals": bool(display.get("show_cardinal_directions", False)),
    }


def _preview_dimensions(
    paper: Any,
    width: Any = None,
    height: Any = None,
) -> tuple[float, float]:
    """Return a useful aspect ratio even while a custom value is incomplete."""

    selected = str(paper or "a4").lower()
    if selected == "custom":
        custom_width = _safe_float(width)
        custom_height = _safe_float(height)
        if custom_width and custom_height and custom_width > 0 and custom_height > 0:
            return custom_width, custom_height
        return 500.0, 700.0
    return _PAPER_DIMENSIONS_MM.get(selected, _PAPER_DIMENSIONS_MM["a4"])


def _config_from_form_values(
    base_config: Mapping[str, Any],
    values: Mapping[str, Any],
    location: ResolvedLocation | None = None,
    *,
    output_directory: str | os.PathLike[str] | None = None,
) -> dict[str, Any]:
    """Build a renderer config from the current form snapshot.

    This is intentionally independent of NiceGUI controls.  Save and
    Generate both use it, which prevents a stale ``state.config`` from
    bypassing a changed date, message, print option, or advanced toggle.
    """

    config = copy.deepcopy(dict(base_config))
    event_cfg = config.setdefault("event", {})
    if not isinstance(event_cfg, dict):
        event_cfg = {}
        config["event"] = event_cfg
    place = str(values.get("place") or "").strip()
    if not place and location is not None:
        place = location.display_name
    if "display_place" in values:
        display_place = str(values.get("display_place") or "").strip() or place
    else:
        # Preserve the pre-selector helper contract for callers that only know
        # the old single place field.
        display_place = place
    # Fold and offset belong to one local instant. Never carry them to
    # another date, time or timezone, even when editing a saved project.
    moment = (str(values.get("date") or "").strip(), str(values.get("time") or "").strip(),
              location.timezone if location else None)
    if moment != tuple(event_cfg.get(k) for k in ("date", "time", "timezone")):
        event_cfg.pop("fold", None)
        event_cfg.pop("utc_offset", None)
    if "fold" in values:
        if values["fold"] is None:
            event_cfg.pop("fold", None)
        else:
            event_cfg["fold"] = int(values["fold"])
            event_cfg.pop("utc_offset", None)
    event_cfg.update({
        "date": str(values.get("date") or "").strip(),
        "time": str(values.get("time") or "").strip(),
        "place": place,
        "display_place": display_place,
        "time_precision": values.get("time_precision") or event_cfg.get("time_precision") or "exact",
    })
    # Coordinates are only carried by an explicitly confirmed location.
    for key in ("latitude", "longitude", "timezone", "resolved_coordinates"):
        event_cfg.pop(key, None)
    if location is not None:
        event_cfg.update(location.as_event_fields())
        # The computational place and print label are deliberately separate.
        event_cfg["display_place"] = display_place or location.display_name

    display_cfg = config.setdefault("display_metadata", {})
    if not isinstance(display_cfg, dict):
        display_cfg = {}
        config["display_metadata"] = display_cfg
    display_cfg.update({
        "custom_message": str(values.get("custom_message") or "") or None,
        "show_coordinates": bool(values.get("show_coordinates", False)),
        "show_timezone": bool(values.get("show_timezone", False)),
        "show_cardinal_directions": bool(values.get("show_cardinals", False)),
    })
    # Older integrations may omit the title field entirely.  In that case
    # retain the existing title; an explicit blank from the GUI removes it.
    title_key = "title" if "title" in values else "custom_title" if "custom_title" in values else None
    if title_key is not None:
        display_cfg["title"] = str(values.get(title_key) or "").strip() or None

    if "style_preset" in values:
        config["style_preset"] = normalise_style_preset(
            values.get("style_preset"),
            default=normalise_style_preset(config.get("style_preset"), default=DEFAULT_STYLE_PRESET),
        )

    visual_cfg = config.setdefault("visual", {})
    if not isinstance(visual_cfg, dict):
        visual_cfg = {}
        config["visual"] = visual_cfg
    constellations = visual_cfg.setdefault("constellations", {})
    if not isinstance(constellations, dict):
        constellations = {}
        visual_cfg["constellations"] = constellations
    constellations.update({
        "lines": bool(values.get("show_constellation_lines", True)),
        "labels": bool(values.get("show_constellation_names", True)),
    })
    bright_stars = visual_cfg.setdefault("bright_star_labels", {})
    if not isinstance(bright_stars, dict):
        bright_stars = {}
        visual_cfg["bright_star_labels"] = bright_stars
    bright_stars["enabled"] = bool(values.get("show_star_names", True))
    planets = visual_cfg.setdefault("planets", {})
    if not isinstance(planets, dict):
        planets = {}
        visual_cfg["planets"] = planets
    planets.update({
        "labels": bool(values.get("show_planet_labels", True)),
        "show_moon": bool(values.get("show_moon", True)),
        "show_sun": bool(values.get("show_sun", False)),
    })
    if "show_border" in values:
        border = visual_cfg.setdefault("border", {})
        if not isinstance(border, dict):
            border = {}
            visual_cfg["border"] = border
        border["enabled"] = bool(values.get("show_border"))

    if values.get("inks") is not None:
        apply_inks(visual_cfg, values["inks"])

    selected_paper = str(values.get("paper_size") or "a4").lower()
    print_cfg = config.setdefault("print", {})
    if not isinstance(print_cfg, dict):
        print_cfg = {}
        config["print"] = print_cfg
    print_cfg.update({
        "paper_size": selected_paper,
        "orientation": "portrait",
        "bleed_mm": float(_safe_float(values.get("bleed_mm")) or 0),
        "crop_marks": bool(values.get("crop_marks", False)),
        "dpi": int(_safe_float(values.get("dpi")) or 150),
    })
    if selected_paper == "custom":
        print_cfg.update({
            "width_mm": _safe_float(values.get("width_mm")),
            "height_mm": _safe_float(values.get("height_mm")),
        })
    else:
        print_cfg.pop("width_mm", None)
        print_cfg.pop("height_mm", None)

    if output_directory is not None:
        config["output"] = {"directory": str(output_directory)}
    return config


def _paper_label(paper: str) -> str:
    return "Custom" if str(paper).lower() == "custom" else str(paper).upper()


def _svg_data_uri(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


def _open_output_folder(path: Path) -> None:
    """Open an output folder only when the user explicitly asks for it."""

    # This is intentionally best-effort and never part of rendering.  The
    # browser remains the stable default; a local desktop shell may opt in.
    import subprocess
    import sys

    if sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    elif os.name == "nt":
        os.startfile(str(path))  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["xdg-open", str(path)])


def create_app(
    engine: StarMapEngine | None = None,
    *,
    page_path: str = "/",
) -> Any:
    """Register and return the NiceGUI app without starting a server.

    ``ui.run`` belongs in ``app.py`` so embedding applications can configure
    the host, port, and native/browser mode themselves.
    """

    _require_nicegui()
    selected_engine = engine or StarMapEngine()

    # Registering a second page in one interpreter is usually accidental and
    # causes confusing duplicate routes.  A separate app process is the
    # supported multi-instance path.
    global _PAGE_REGISTERED
    if _PAGE_REGISTERED:
        return app
    _PAGE_REGISTERED = True

    if page_path == "/":
        from .studio_api import register
        register(app, selected_engine, page_path)
        page_path = "/classic"

    @ui.page(page_path)
    def page(client: Any) -> None:
        # NiceGUI invokes a page builder once per browser client. Keeping the
        # state allocation here prevents tabs/sessions from sharing form
        # values, confirmed locations, previews, or dirty flags.
        state = _GUIState(engine=selected_engine)
        client.on_delete(state.cleanup)
        _build_page(state)

    return app


def _build_page(state: _GUIState) -> None:
    """Build one page instance.  All controls close over the public engine."""

    engine = state.engine
    ui.add_head_html(
        """
        <style>
          :root { background: #f4f3ef; color-scheme: light; }
          body { margin: 0; background: #f4f3ef; color: #252521; }
          .tpsm-shell { min-height: 100vh; background: #f4f3ef; color: #252521; }
          .tpsm-control { flex: 0 0 clamp(280px, 30vw, 420px); background: #fff; border-right: 1px solid #d6d5cf; }
          .tpsm-preview { background: #ecebe6; }
          .tpsm-paper { background: #0d0d0d; box-shadow: 0 16px 52px rgba(44,43,39,.18); }
          .tpsm-kicker { letter-spacing: .16em; font-size: .68rem; color: #6f6e68; }
          .tpsm-muted { color: #686762; }
          .tpsm-paper .tpsm-muted { color: #aaa9a3; }
          .tpsm-status { min-height: 1.5rem; color: #575650; }
          .q-field--outlined .q-field__control:before { border-color: #c2c0b8; }
          .q-field--outlined:hover .q-field__control:before { border-color: #88867e; }
          .q-card { background: #fff; color: #252521; }
          .q-dialog__backdrop { background: rgba(43,42,38,.36); }
          @media (max-width: 900px) {
            .tpsm-shell > .row { flex-wrap: wrap; }
            .tpsm-control { flex: 0 0 100%; border-right: 0; border-bottom: 1px solid #d6d5cf; }
            .tpsm-preview { min-height: 70vh; }
          }
        </style>
        """
    )
    starter = engine.new_project()
    starter_values = _form_values_from_config(
        starter,
        custom_size_fallback=("500", "700"),
        style_defaults=engine.style_preset_defaults(starter.get("style_preset", DEFAULT_STYLE_PRESET)),
    )
    # ``engine.new_project`` intentionally remains the maintained Greenwich
    # example fixture for CLI/API callers. The GUI has a separate empty event
    # starter and must not invent a moment or place for a new page.
    starter_values.update({"date": "", "time": "", "place": "", "display_place": ""})

    # Local references are defined before callbacks so every callback can
    # update the corresponding control without reaching into NiceGUI internals.
    place_input: Any
    display_place_input: Any
    date_input: Any
    time_input: Any
    style_select: Any
    paper_select: Any
    width_input: Any
    height_input: Any
    message_input: Any
    title_input: Any
    summary_label: Any
    candidate_box: Any
    status_label: Any
    technical_label: Any
    preview_html: Any
    custom_size_box: Any
    advanced_expansion: Any
    location_dialog: Any
    export_dialog: Any
    open_dialog: Any
    save_dialog: Any
    open_project_input: Any
    save_project_input: Any
    save_button: Any
    export_button: Any
    generate_button: Any
    search_button: Any
    zoom_label: Any
    export_summary: Any
    show_constellation_lines: Any
    show_constellation_names: Any
    show_star_names: Any
    show_border: Any
    show_planet_labels: Any
    show_moon: Any
    show_sun: Any
    show_coordinates: Any
    show_timezone: Any
    show_cardinals: Any
    bleed_input: Any
    dpi_input: Any
    crop_marks: Any
    confirm_name: Any
    confirm_latitude: Any
    confirm_longitude: Any
    confirm_timezone: Any

    def set_status(text: str) -> None:
        status_label.text = text

    def show_error(error: BaseException) -> None:
        message, details = _error_message(error)
        state.technical_details = details
        technical_label.text = details or "No additional details were provided."
        set_status(message)
        ui.notify(message, type="negative", multi_line=True)

    def show_success(text: str) -> None:
        set_status(text)
        ui.notify(text, type="positive")

    def set_busy(value: bool, text: str | None = None) -> None:
        state.busy = value
        if text:
            set_status(text)
        controls_busy = value or state.preview_in_flight or state.transition_in_flight
        generate_button.enabled = not controls_busy
        search_button.enabled = not controls_busy
        save_button.enabled = not controls_busy
        export_button.enabled = state.preview_is_current and not controls_busy

    def _preview_frame_style() -> str:
        width, height = _preview_dimensions(
            paper_select.value,
            width_input.value,
            height_input.value,
        )
        ratio = width / height
        return (
            f"aspect-ratio:{ratio:.6f}; width:min(100%, 56vh); max-width:100%; "
            "max-height:68vh; display:flex; align-items:center; justify-content:center;"
        )

    def render_pending_preview(message: str = "Generate preview to update this frame.") -> None:
        """Show the selected paper ratio while no current SVG is available."""

        preview_html.content = (
            f'<div class="tpsm-paper" style="{_preview_frame_style()}">'
            f'<div class="text-center tpsm-muted">{html.escape(message)}</div>'
            "</div>"
        )

    def set_unsaved(value: bool) -> None:
        if state.unsaved != value:
            state.unsaved = value
            ui.run_javascript("window.onbeforeunload = " + (
                "(e) => { e.preventDefault(); e.returnValue = ''; }" if value else "null"
            ))

    def mark_dirty(_: Any = None) -> None:
        """Invalidate all rendered artifacts after an editable form change."""

        if state.suppress_dirty:
            return
        set_unsaved(True)
        state.invalidate_preview()
        render_pending_preview()
        export_button.enabled = False
        set_status("Changes pending — Generate preview to refresh the SVG and exports.")

    def refresh_fold(event: Mapping[str, Any] | None = None) -> None:
        options = engine.repeated_time_offsets(
            date_input.value, time_input.value, state.location.timezone if state.location else ""
        )
        selected = None
        if event and options:
            selected = event.get("fold")
            if selected is None:
                selected = next((k for k, v in options.items() if v == event.get("utc_offset")), None)
        fold_select.set_options(
            {k: f"{'First' if k == 0 else 'Second'} occurrence (UTC{v})" for k, v in options.items()},
            value=selected if selected in options else None,
        )
        fold_select.set_visibility(bool(options))

    def moment_changed(_: Any = None) -> None:
        if not state.suppress_dirty:
            refresh_fold()
            mark_dirty()

    def label_changed(_: Any = None) -> None:
        if not state.suppress_dirty:
            label = str(display_place_input.value or "").strip()
            state.custom_label = bool(label and label != str(place_input.value or "").strip())
            mark_dirty()

    def place_changed(_: Any = None) -> None:
        """A new place string must never inherit the previous coordinates."""

        if state.suppress_dirty:
            return
        value = str(place_input.value or "").strip()
        confirmed_name = state.location.display_name if state.location is not None else None
        if value != confirmed_name:
            state.clear_location()
            candidate_box.clear()
            update_summary(None)
            if not state.custom_label:
                display_place_input.value = ""
            refresh_fold()
        mark_dirty()

    def set_inks(colors) -> None:
        previous = state.suppress_dirty
        state.suppress_dirty = True
        try:
            for field, value in zip(ink_fields, colors):
                field.value = value
        finally:
            state.suppress_dirty = previous

    def choose_inks(name=None) -> None:
        set_inks(PALETTES[name] if name else visual_inks(engine.style_preset_defaults(style_select.value)))
        mark_dirty()

    def style_changed(_: Any = None) -> None:
        """Reset visual overrides to the selected preset, keeping text/data."""

        if state.suppress_dirty:
            return
        try:
            selected = normalise_style_preset(style_select.value)
            # Snapshot current controls first so event coordinates, print
            # label, title, and message survive the visual reset.
            snapshot = current_config()
            state.config = engine.apply_style_preset(snapshot, selected)
            old_default = visual_inks(engine.style_preset_defaults(state.style_preset))
            if tuple(field.value for field in ink_fields) == old_default:
                set_inks(visual_inks(engine.style_preset_defaults(selected)))
            state.style_preset = selected
            controls = _style_control_values(engine, selected)
            state.suppress_dirty = True
            try:
                show_border.value = controls["show_border"]
                show_constellation_lines.value = controls["show_constellation_lines"]
                show_constellation_names.value = controls["show_constellation_names"]
                show_star_names.value = controls["show_star_names"]
                show_planet_labels.value = controls["show_planet_labels"]
                show_moon.value = controls["show_moon"]
                show_sun.value = controls["show_sun"]
            finally:
                state.suppress_dirty = False
            mark_dirty()
        except BaseException as error:
            show_error(error)

    def current_config() -> dict[str, Any]:
        """Build a renderer request without inventing personal text/data."""

        # Start from the loaded/last-generated config so unexposed data
        # settings survive a Save or a subsequent Generate.  Every editable
        # field is then overwritten from the current controls below.
        values = {
            "inks": [field.value for field in ink_fields],
            "time_precision": precision_select.value,
            "date": date_input.value,
            "time": time_input.value,
            "place": place_input.value,
            "display_place": display_place_input.value,
            "title": title_input.value,
            "style_preset": style_select.value,
            "paper_size": paper_select.value,
            "width_mm": width_input.value,
            "height_mm": height_input.value,
            "bleed_mm": bleed_input.value,
            "dpi": dpi_input.value,
            "crop_marks": crop_marks.value,
            "custom_message": message_input.value,
            "show_constellation_lines": show_constellation_lines.value,
            "show_constellation_names": show_constellation_names.value,
            "show_star_names": show_star_names.value,
            "show_border": show_border.value,
            "show_planet_labels": show_planet_labels.value,
            "show_moon": show_moon.value,
            "show_sun": show_sun.value,
            "show_coordinates": show_coordinates.value,
            "show_timezone": show_timezone.value,
            "show_cardinals": show_cardinals.value,
        }
        if fold_select.visible:
            values["fold"] = fold_select.value
        base_config = state.config if state.config is not None else engine.new_project()
        return _canonical_gui_config(_config_from_form_values(
            base_config,
            values,
            state.location,
        ))

    def refresh_custom_size() -> None:
        custom_size_box.set_visibility(str(paper_select.value or "").lower() == "custom")

    def paper_changed(_: Any = None) -> None:
        refresh_custom_size()
        mark_dirty()

    def render_candidates() -> None:
        candidate_box.clear()
        if not state.candidates:
            return
        with candidate_box:
            ui.label("Choose a place to continue").classes("tpsm-muted text-caption")
            for index, candidate in enumerate(state.candidates):
                with ui.button(
                    candidate.display_name,
                    on_click=lambda _, index=index: open_location_dialog(index),
                ).props("flat no-caps align=left").classes("w-full text-left"):
                    ui.label(
                        f"{candidate.latitude:.2f}° · {candidate.longitude:.2f}° · {candidate.timezone or 'timezone to confirm'}"
                    ).classes("text-caption tpsm-muted")

    def update_summary(location: ResolvedLocation | None) -> None:
        if location is None:
            summary_label.text = "No location confirmed yet"
            return
        ns = "N" if location.latitude >= 0 else "S"
        ew = "E" if location.longitude >= 0 else "W"
        summary_label.text = (
            f"{location.display_name}\n"
            f"{abs(location.latitude):.2f}° {ns} · {abs(location.longitude):.2f}° {ew}\n"
            f"{location.timezone}"
        )

    def set_confirm_fields(
        location: LocationCandidate | ResolvedLocation | None,
        *,
        query: str | None = None,
    ) -> None:
        state.pending_candidate = location
        state.suppress_dirty = True
        try:
            if location is None:
                confirm_name.value = str(place_input.value or query or "")
                confirm_latitude.value = ""
                confirm_longitude.value = ""
                confirm_timezone.value = ""
                return
            confirm_name.value = location.display_name
            confirm_latitude.value = f"{location.latitude:.6f}"
            confirm_longitude.value = f"{location.longitude:.6f}"
            confirm_timezone.value = getattr(location, "timezone", None) or ""
        finally:
            state.suppress_dirty = False

    def open_location_dialog(index: int | None = None) -> None:
        if index is None:
            set_confirm_fields(state.location, query=str(place_input.value or ""))
        else:
            set_confirm_fields(state.candidates[index])
        location_dialog.open()

    async def search_locations() -> None:
        query = str(place_input.value or "").strip()
        if not query:
            show_error(ValueError("Enter a place name before searching."))
            return
        search_revision = state.input_revision
        set_busy(True, "Resolving location…")
        try:
            candidates = await _io_bound(engine.search_locations, query)
            if state.input_revision != search_revision:
                return
            state.candidates = candidates
            if not state.candidates:
                raise StarMapError("No place matched that search. Try a broader name or adjust coordinates manually.")
            render_candidates()
            if len(state.candidates) == 1:
                set_confirm_fields(state.candidates[0])
                location_dialog.open()
                set_status("One result found — confirm or adjust its coordinates.")
            else:
                set_status(f"{len(state.candidates)} results found — choose one to confirm.")
                ui.notify("Several places matched. Choose the intended location.", type="info")
        except BaseException as error:
            if state.input_revision == search_revision:
                show_error(error)
        finally:
            set_busy(False)

    async def confirm_location() -> None:
        confirm_revision = state.input_revision
        try:
            lat = _safe_float(confirm_latitude.value)
            lon = _safe_float(confirm_longitude.value)
            if lat is None or lon is None:
                raise ValueError("Enter both latitude and longitude.")
            resolved = await _io_bound(
                engine.confirm_location,
                state.pending_candidate,
                query=str(place_input.value or "").strip() or None,
                latitude=lat,
                longitude=lon,
                timezone=str(confirm_timezone.value or "").strip() or None,
                display_name=str(confirm_name.value or place_input.value or "").strip() or None,
            )
            if state.input_revision != confirm_revision:
                return
            same_zone = state.location is not None and state.location.timezone == resolved.timezone
            state.location = resolved
            state.suppress_dirty = True
            try:
                place_input.value = resolved.display_name
                if not same_zone:
                    refresh_fold()
                if not state.custom_label:
                    display_place_input.value = resolved.display_name
            finally:
                state.suppress_dirty = False
            update_summary(resolved)
            candidate_box.clear()
            location_dialog.close()
            mark_dirty()
            show_success("Location confirmed.")
        except BaseException as error:
            if state.input_revision == confirm_revision:
                show_error(error)

    async def generate_preview() -> None:
        missing = _missing_gui_inputs(
            date_input.value,
            time_input.value,
            place_input.value,
            state.location,
        )
        if fold_select.visible and fold_select.value is None:
            missing.append("This time occurs twice. Choose the first or second occurrence")
        if missing:
            show_error(ValueError(" · ".join(missing) + "."))
            return
        if state.busy or state.preview_in_flight or state.transition_in_flight:
            return
        try:
            config = current_config()
        except BaseException as error:
            show_error(error)
            return
        request = state.begin_preview()
        if request is None:
            return
        preview_token, input_revision = request
        preview_directory = state.render_directory / f"preview-{preview_token}"
        set_busy(True, "Preparing event…")
        try:
            set_status("Computing sky and rendering SVG preview…")
            # Keep the canonical config independent of this page's ephemeral
            # workspace. The engine still renders all three artifacts once.
            result = await _io_bound(
                engine.generate_preview,
                config,
                output_directory=preview_directory,
            )
            if result.svg_path is None:
                raise StarMapError("The renderer did not produce an SVG preview.")
            if not state.commit_preview(preview_token, input_revision, config, result):
                # The user edited the form, opened a project, or started a
                # new project while the worker was rendering.  Its artifacts
                # stay isolated on disk, but cannot become the current page
                # preview or change the current status.
                return
            state.zoom = 1.0
            update_zoom()
            export_button.enabled = True
            show_success("Ready — SVG preview generated.")
        except BaseException as error:
            # Expected location/render errors are shown without exposing a
            # traceback; candidate buttons remain visible in the left rail.
            if state.preview_request_is_current(preview_token, input_revision):
                show_error(error)
        finally:
            if state.finish_preview(preview_token):
                set_busy(False)

    def update_zoom() -> None:
        zoom_label.text = f"{round(state.zoom * 100):d}%"
        if state.result is None or state.result.svg_path is None:
            return
        preview_html.content = (
            f'<div class="tpsm-paper inline-block" style="{_preview_frame_style()} line-height:0; transform:scale({state.zoom:.3f}); transform-origin:center center;">'
            f'<img src="{_svg_data_uri(state.result.svg_path)}" alt="Astronomical star map preview" style="display:block; max-width:100%; max-height:68vh; width:auto; height:auto;" />'
            "</div>"
        )

    def zoom_to(value: float) -> None:
        state.zoom = max(0.35, min(2.5, float(value)))
        update_zoom()

    def fit_preview() -> None:
        """Fit the SVG inside the frame's width/height-constrained image box."""

        state.zoom = 1.0
        update_zoom()

    async def export_format(fmt: str) -> None:
        if not state.preview_is_current:
            show_error(StarMapError("Generate a fresh preview before exporting."))
            return
        try:
            set_busy(True, f"Exporting {fmt.upper()}…")
            # Generate already produced PDF/SVG/PNG in the same RenderResult.
            # Download that exact file; invoking the public export operation
            # here would silently run the renderer a second time.
            path = _preview_artifact(state.result, fmt)
            ui.download(str(path))
            show_success(f"{fmt.upper()} export ready.")
        except BaseException as error:
            show_error(error)
            if "missing" in str(error).casefold():
                state.invalidate_preview()
                render_pending_preview("Preview file missing — Generate again.")
                export_button.enabled = False
        finally:
            set_busy(False)

    def open_exports() -> None:
        if not state.preview_is_current or state.config is None:
            show_error(StarMapError("Generate a fresh preview before exporting."))
            return
        config = state.config or {}
        print_config = config.get("print") if isinstance(config, Mapping) else {}
        print_config = print_config if isinstance(print_config, Mapping) else {}
        selected_paper = str(print_config.get("paper_size") or "a4").lower()
        if selected_paper == "custom":
            width = _safe_float(print_config.get("width_mm"))
            height = _safe_float(print_config.get("height_mm"))
        else:
            width, height = _PAPER_DIMENSIONS_MM.get(selected_paper, _PAPER_DIMENSIONS_MM["a4"])
        bleed = _safe_float(print_config.get("bleed_mm")) or 0
        if width is None or height is None:
            export_summary.text = "Print dimensions are pending validation."
        else:
            export_summary.text = f"Finished size: {width:g} × {height:g} mm · Bleed: {bleed:g} mm · Vector PDF"
        export_dialog.open()

    async def _save_to_path(path_value: Any) -> None:
        try:
            # Save always reflects the controls currently on screen.  It must
            # not silently persist a previous render after the form is dirty.
            config = current_config()
            path_text = str(path_value or "my-star-map.starmap").strip()
            path = Path(path_text).expanduser()
            revision = state.input_revision
            saved_path = await _io_bound(engine.save_project, config, path)
            save_dialog.close()
            if revision != state.input_revision:
                ui.notify(f"Saved earlier settings to {saved_path.name}. Current changes remain unsaved.")
                return
            state.project_path = saved_path
            set_unsaved(False)
            state.config = config
            show_success(f"Saved {state.project_path.name}.")
        except BaseException as error:
            show_error(error)

    async def save_project() -> None:
        """Save in place, or ask for a filename when this is a new project."""

        if state.project_path is None:
            save_project_input.value = ""
            save_dialog.open()
            return
        await _save_to_path(state.project_path)

    async def confirm_save_project() -> None:
        await _save_to_path(save_project_input.value)

    async def allow_discard() -> bool:
        return not state.unsaved or bool(await discard_dialog)

    def open_project() -> None:
        open_project_input.value = ""
        open_dialog.open()

    async def open_project_file() -> None:
        if not await allow_discard():
            return
        open_revision: int | None = None
        if not state.begin_transition():
            return
        try:
            path_text = str(open_project_input.value or "").strip()
            if not path_text:
                raise ValueError("Choose a .starmap project file to open.")
            path = Path(path_text).expanduser()
            # Opening a project invalidates a render already running in the
            # worker.  Its completion may finish later, but it cannot replace
            # the project that is being opened.
            open_revision = state.invalidate_preview()
            render_pending_preview("Opening project…")
            export_button.enabled = False
            set_busy(True, "Opening project…")
            config = await _io_bound(engine.load_project, path)
            values = _form_values_from_config(
                config,
                style_defaults=engine.style_preset_defaults(config.get("style_preset", "archive")),
            )

            # Resolve a stored location before mutating the visible page so a
            # New/Open action during this await cannot leave a half-open file.
            opened_location: ResolvedLocation | None = None
            cfg_event = _event_from_config(config)
            if cfg_event.get("latitude") is not None and cfg_event.get("longitude") is not None and cfg_event.get("timezone"):
                try:
                    opened_location = await _io_bound(
                        engine.resolve_location,
                        cfg_event,
                        # The computational name stays independent from the
                        # print-only display label.
                        display_name=cfg_event.get("place") or cfg_event.get("display_place"),
                    )
                except BaseException:
                    # Keep the opened values visible; the user can correct
                    # invalid coordinates/timezone in Confirm / Adjust.
                    opened_location = None
            if state.input_revision != open_revision:
                return

            state.suppress_dirty = True
            try:
                base = engine.style_preset_defaults(values["style_preset"])
                saved = config.get("visual") or {}
                base["typography"].update(saved.get("typography") or {})
                base.update({k: saved[k] for k in ("background", "foreground", "secondary") if k in saved})
                set_inks(visual_inks(base))
                precision_select.value = values["time_precision"]
                date_input.value = values["date"]
                time_input.value = values["time"]
                place_input.value = values["place"]
                display_place_input.value = values["display_place"]
                title_input.value = values["title"]
                style_select.value = values["style_preset"]
                paper_select.value = values["paper_size"]
                width_input.value = values["width_mm"]
                height_input.value = values["height_mm"]
                bleed_input.value = values["bleed_mm"]
                dpi_input.value = values["dpi"]
                crop_marks.value = values["crop_marks"]
                message_input.value = values["custom_message"]
                show_constellation_lines.value = values["show_constellation_lines"]
                show_constellation_names.value = values["show_constellation_names"]
                show_star_names.value = values["show_star_names"]
                show_border.value = values["show_border"]
                show_planet_labels.value = values["show_planet_labels"]
                show_moon.value = values["show_moon"]
                show_sun.value = values["show_sun"]
                show_coordinates.value = values["show_coordinates"]
                show_timezone.value = values["show_timezone"]
                show_cardinals.value = values["show_cardinals"]
            finally:
                state.suppress_dirty = False
            refresh_custom_size()

            # Opening a project always discards the previous preview/location
            # first, so a file without coordinates cannot inherit old state.
            state.config = _canonical_gui_config(config)
            state.style_preset = values["style_preset"]
            state.project_path = path
            state.clear_location()
            state.location = opened_location
            state.custom_label = bool(values["display_place"] and values["display_place"] != values["place"])
            refresh_fold(cfg_event)
            set_unsaved(False)
            state.result = None
            state.dirty = False
            state.technical_details = ""
            technical_label.text = ""
            candidate_box.clear()
            state.zoom = 1.0
            zoom_label.text = "100%"
            update_summary(state.location)
            render_pending_preview("Project opened — Generate preview when ready.")
            export_button.enabled = False
            show_success(f"Opened {path.name}.")
            open_dialog.close()
        except BaseException as error:
            if open_revision is None or state.input_revision == open_revision:
                show_error(error)
        finally:
            state.finish_transition()
            set_busy(False)

    async def new_project() -> None:
        if not await allow_discard():
            return
        # A render that was started for the previous project must never be
        # allowed to publish after this reset.
        state.invalidate_preview()
        state.suppress_dirty = True
        try:
            set_inks(visual_inks(engine.style_preset_defaults(DEFAULT_STYLE_PRESET)))
            precision_select.value = "exact"
            date_input.value = starter_values["date"]
            time_input.value = starter_values["time"]
            place_input.value = starter_values["place"]
            display_place_input.value = starter_values["display_place"]
            title_input.value = starter_values["title"]
            style_select.value = DEFAULT_STYLE_PRESET
            paper_select.value = starter_values["paper_size"]
            width_input.value = starter_values["width_mm"]
            height_input.value = starter_values["height_mm"]
            bleed_input.value = starter_values["bleed_mm"]
            dpi_input.value = starter_values["dpi"]
            crop_marks.value = starter_values["crop_marks"]
            message_input.value = starter_values["custom_message"]
            show_constellation_lines.value = starter_values["show_constellation_lines"]
            show_constellation_names.value = starter_values["show_constellation_names"]
            show_star_names.value = starter_values["show_star_names"]
            show_border.value = starter_values["show_border"]
            show_planet_labels.value = starter_values["show_planet_labels"]
            show_moon.value = starter_values["show_moon"]
            show_sun.value = starter_values["show_sun"]
            show_coordinates.value = starter_values["show_coordinates"]
            show_timezone.value = starter_values["show_timezone"]
            show_cardinals.value = starter_values["show_cardinals"]
            open_project_input.value = ""
            save_project_input.value = ""
        finally:
            state.suppress_dirty = False
        refresh_custom_size()
        state.config = None
        state.style_preset = DEFAULT_STYLE_PRESET
        state.clear_location()
        state.result = None
        state.dirty = False
        state.project_path = None
        state.custom_label = False
        refresh_fold()
        set_unsaved(False)
        state.technical_details = ""
        technical_label.text = ""
        state.zoom = 1.0
        zoom_label.text = "100%"
        candidate_box.clear()
        update_summary(None)
        render_pending_preview("Your SVG preview will appear here.")
        export_button.enabled = False
        advanced_expansion.value = False
        set_status("New project")

    # Main page layout -----------------------------------------------------
    with ui.column().classes("tpsm-shell w-full gap-0"):
        with ui.row().classes("w-full items-center justify-between px-8 py-5 border-b").style("border-color:#d6d5cf"):
            with ui.column().classes("gap-0"):
                ui.label("TIME & PLACE STAR MAP").classes("text-subtitle1 text-weight-medium")
                ui.label("A quiet, print-first reconstruction of a real sky").classes("tpsm-kicker")
            with ui.row().classes("items-center gap-2"):
                ui.button("New", on_click=new_project).props("flat no-caps")
                ui.button("Open", on_click=open_project).props("flat no-caps")
                save_button = ui.button("Save", on_click=save_project).props("flat no-caps")
                export_button = ui.button("Export", on_click=open_exports).props("unelevated no-caps").classes("bg-grey-2 text-black")
                export_button.enabled = False

        with ui.row().classes("w-full items-stretch no-wrap"):
            with ui.column().classes("tpsm-control p-7 gap-5"):
                ui.label("STYLE").classes("tpsm-kicker")
                style_select = ui.select(
                    STYLE_PRESET_LABELS,
                    value=starter_values["style_preset"],
                    label="Style",
                    on_change=style_changed,
                ).props("outlined dense").classes("w-full")

                ui.label("MOMENT").classes("tpsm-kicker")
                date_input = ui.input("Date", value=starter_values["date"], on_change=moment_changed).props("outlined dense type=date")
                time_input = ui.input("Time", value=starter_values["time"], on_change=moment_changed).props("outlined dense type=time")

                precision_select = ui.select(
                    {"exact": "Exact", "approximate": "Approximate"}, value="exact",
                    label="Time precision", on_change=mark_dirty,
                ).props("outlined dense").classes("w-full")
                fold_select = ui.select({}, label="Repeated local time", on_change=mark_dirty).props("outlined dense").classes("w-full")
                fold_select.set_visibility(False)
                with ui.row().classes("items-end w-full no-wrap gap-2"):
                    place_input = ui.input("Place", value=starter_values["place"], on_change=place_changed).props("outlined dense").classes("grow")
                    search_button = ui.button("Search", on_click=search_locations).props("outline no-caps")
                summary_label = ui.label("No location confirmed yet").classes("tpsm-muted text-caption whitespace-pre-line")
                candidate_box = ui.column().classes("w-full gap-1")
                ui.button("Confirm / Adjust location", on_click=lambda: open_location_dialog()).props("flat no-caps align=left")
                display_place_input = ui.input(
                    "Print place label",
                    value=starter_values["display_place"],
                    on_change=label_changed,
                ).props("outlined dense").classes("w-full")
                ui.label("Print label only; changing it keeps the confirmed coordinates.").classes("tpsm-muted text-caption")

                ink_fields = []
                with ui.expansion("配色 · Colors", icon="palette").classes("w-full"):
                    with ui.grid(columns=2).classes("w-full gap-2"):
                        for name, colors in PALETTES.items():
                            ui.button(name, on_click=lambda n=name: choose_inks(n), color=None).props(
                                "unelevated no-caps"
                            ).style(f"background:{colors[0]};color:{colors[3]}")
                    with ui.grid(columns=2).classes("w-full gap-2"):
                        for label, value in zip(("背景", "星点与正文", "连线与日期", "标题"),
                                                visual_inks(engine.style_preset_defaults(DEFAULT_STYLE_PRESET))):
                            ink_fields.append(ui.color_input(label, value=value, preview=True, on_change=mark_dirty)
                                              .props("outlined dense").classes("w-full"))
                    ui.button("恢复当前样式原色", on_click=lambda: choose_inks()).props("flat no-caps")
                ui.label("PRINT").classes("tpsm-kicker q-mt-md")
                paper_select = ui.select(
                    PAPER_LABELS,
                    value=starter_values["paper_size"],
                    label="Print size",
                    on_change=paper_changed,
                ).props("outlined dense").classes("w-full")
                custom_size_box = ui.column().classes("w-full gap-2")
                with custom_size_box:
                    with ui.row().classes("w-full no-wrap gap-2"):
                        width_input = ui.input("Width (mm)", value=starter_values["width_mm"], on_change=mark_dirty).props("outlined dense type=number min=100")
                        height_input = ui.input("Height (mm)", value=starter_values["height_mm"], on_change=mark_dirty).props("outlined dense type=number min=100")
                ui.label("竖版宽高比 0.60–0.80，尺寸为裁切后净尺寸。").classes("tpsm-muted text-caption")
                refresh_custom_size()

                ui.label("MESSAGE").classes("tpsm-kicker q-mt-md")
                title_input = ui.input("Title (optional)", value=starter_values["title"], on_change=mark_dirty).props("outlined dense")
                message_input = ui.textarea("Message (optional)", value=starter_values["custom_message"], on_change=mark_dirty).props("outlined autogrow maxlength=500")
                ui.label("Your words are kept as written; an empty field creates no message block.").classes("tpsm-muted text-caption")

                advanced_expansion = ui.expansion("Customize / Advanced", value=False).classes("w-full")
                with advanced_expansion:
                    ui.label("SKY").classes("tpsm-kicker")
                    show_constellation_lines = ui.checkbox("Constellation lines", value=starter_values["show_constellation_lines"], on_change=mark_dirty)
                    show_constellation_names = ui.checkbox("Constellation names", value=starter_values["show_constellation_names"], on_change=mark_dirty)
                    show_star_names = ui.checkbox("Bright star names", value=starter_values["show_star_names"], on_change=mark_dirty)
                    show_border = ui.checkbox("Border", value=starter_values["show_border"], on_change=mark_dirty)
                    show_planet_labels = ui.checkbox("Planet labels", value=starter_values["show_planet_labels"], on_change=mark_dirty)
                    show_moon = ui.checkbox("Moon", value=starter_values["show_moon"], on_change=mark_dirty)
                    show_sun = ui.checkbox("Sun", value=starter_values["show_sun"], on_change=mark_dirty)
                    ui.label("DETAILS").classes("tpsm-kicker q-mt-sm")
                    show_coordinates = ui.checkbox("Coordinates", value=starter_values["show_coordinates"], on_change=mark_dirty)
                    show_timezone = ui.checkbox("Timezone", value=starter_values["show_timezone"], on_change=mark_dirty)
                    show_cardinals = ui.checkbox("Cardinal directions", value=starter_values["show_cardinals"], on_change=mark_dirty)
                    ui.label("PRINT").classes("tpsm-kicker q-mt-sm")
                    with ui.row().classes("w-full no-wrap gap-2"):
                        bleed_input = ui.input("Bleed (mm)", value=starter_values["bleed_mm"], on_change=mark_dirty).props("outlined dense type=number min=0 step=0.5").classes("grow")
                        dpi_input = ui.input("DPI", value=starter_values["dpi"], on_change=mark_dirty).props("outlined dense type=number min=72").classes("grow")
                    crop_marks = ui.checkbox("Crop marks", value=starter_values["crop_marks"], on_change=mark_dirty)

                with ui.row().classes("w-full items-center gap-2"):
                    generate_button = ui.button("Generate preview", on_click=generate_preview).props("unelevated no-caps").classes("bg-grey-2 text-black grow")
                ui.label("No personal text, astronomical position, or place is invented by this app.").classes("tpsm-muted text-caption")

                with ui.expansion("Technical details", value=False).classes("w-full"):
                    technical_label = ui.label("").classes("text-caption whitespace-pre-wrap")

            with ui.column().classes("tpsm-preview grow p-8 gap-3"):
                with ui.row().classes("items-center justify-between"):
                    ui.label("SVG PREVIEW").classes("tpsm-kicker")
                    with ui.row().classes("items-center gap-1"):
                        ui.button("−", on_click=lambda: zoom_to(state.zoom - 0.1)).props("flat dense")
                        zoom_label = ui.label("100%").classes("tpsm-muted text-caption")
                        ui.button("+", on_click=lambda: zoom_to(state.zoom + 0.1)).props("flat dense")
                        ui.button("Fit", on_click=fit_preview).props("flat no-caps dense")
                        ui.button("100%", on_click=lambda: zoom_to(1.0)).props("flat no-caps dense")
                with ui.element("div").classes("w-full grow flex items-center justify-center overflow-auto").style("min-height:68vh; background:#e4e3dd; border:1px solid #cbc9c1"):
                    preview_html = ui.html(
                        "",
                        sanitize=False,
                    ).classes("max-w-full")
                    render_pending_preview("Your SVG preview will appear here.")
                with ui.row().classes("items-center justify-between w-full"):
                    status_label = ui.label("Ready").classes("tpsm-status text-caption")
                    ui.label("SVG master · PDF print · PNG digital copy").classes("tpsm-muted text-caption")

    # Confirmation dialog --------------------------------------------------
    with ui.dialog() as location_dialog:
        with ui.card().classes("w-full max-w-xl p-6"):
            ui.label("CONFIRM LOCATION").classes("tpsm-kicker")
            ui.label("Choose a candidate, then confirm its coordinates and timezone.").classes("tpsm-muted text-caption")
            # A dependency-free map slot keeps manual calibration reliable in
            # browser mode.  A map provider can be added later without
            # changing the public engine contract.
            ui.html(
                '<div style="height:120px;border:1px solid #cbc9c1;background:#f3f2ee;display:flex;align-items:center;justify-content:center;color:#77756e;font-size:.78rem">Map preview · marker calibration remains available below</div>',
                sanitize=False,
            ).classes("w-full q-my-sm")
            confirm_name = ui.input("Place name", on_change=mark_dirty).props("outlined dense")
            with ui.row().classes("w-full no-wrap gap-2"):
                confirm_latitude = ui.input("Latitude", on_change=mark_dirty).props("outlined dense type=number step=any").classes("grow")
                confirm_longitude = ui.input("Longitude", on_change=mark_dirty).props("outlined dense type=number step=any").classes("grow")
            confirm_timezone = ui.input("IANA timezone (e.g. Europe/London)", on_change=mark_dirty).props("outlined dense")
            with ui.row().classes("justify-end w-full gap-2 q-mt-md"):
                ui.button("Cancel", on_click=location_dialog.close).props("flat no-caps")
                ui.button("Confirm", on_click=confirm_location).props("unelevated no-caps").classes("bg-grey-2 text-black")

    # Project dialogs ------------------------------------------------------
    with ui.dialog() as discard_dialog:
        with ui.card():
            ui.label("Discard unsaved changes?").classes("text-h6")
            ui.label("Cancel to return to your project and save it first.")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=lambda: discard_dialog.submit(False)).props("flat no-caps")
                ui.button("Discard", on_click=lambda: discard_dialog.submit(True)).props("no-caps color=negative")

    with ui.dialog() as open_dialog:
        with ui.card().classes("w-full max-w-md p-6"):
            ui.label("OPEN PROJECT").classes("tpsm-kicker")
            ui.label("Choose a .starmap file to restore its editable settings.").classes("tpsm-muted text-caption")
            open_project_input = ui.input("Project path", placeholder="/path/to/project.starmap").props("outlined dense").classes("w-full q-mt-md")
            with ui.row().classes("justify-end w-full gap-2 q-mt-md"):
                ui.button("Cancel", on_click=open_dialog.close).props("flat no-caps")
                ui.button("Open", on_click=open_project_file).props("unelevated no-caps").classes("bg-grey-2 text-black")

    with ui.dialog() as save_dialog:
        with ui.card().classes("w-full max-w-md p-6"):
            ui.label("SAVE PROJECT").classes("tpsm-kicker")
            ui.label("Save the current settings as a .starmap project.").classes("tpsm-muted text-caption")
            save_project_input = ui.input("Project path", placeholder="my-star-map.starmap").props("outlined dense").classes("w-full q-mt-md")
            with ui.row().classes("justify-end w-full gap-2 q-mt-md"):
                ui.button("Cancel", on_click=save_dialog.close).props("flat no-caps")
                ui.button("Save", on_click=confirm_save_project).props("unelevated no-caps").classes("bg-grey-2 text-black")

    # Export dialog --------------------------------------------------------
    with ui.dialog() as export_dialog:
        with ui.card().classes("w-full max-w-md p-6"):
            ui.label("EXPORT").classes("tpsm-kicker")
            export_summary = ui.label("PDF is the default print master.").classes("tpsm-muted text-caption")
            with ui.column().classes("w-full gap-2 q-mt-md"):
                with ui.row().classes("items-center justify-between w-full"):
                    ui.label("PRINT PDF").classes("text-weight-medium")
                    ui.button("Export PDF", on_click=lambda: export_format("pdf")).props("unelevated no-caps").classes("bg-grey-2 text-black")
                with ui.row().classes("items-center justify-between w-full"):
                    ui.label("SVG MASTER").classes("text-weight-medium")
                    ui.button("Export SVG", on_click=lambda: export_format("svg")).props("outline no-caps")
                with ui.row().classes("items-center justify-between w-full"):
                    ui.label("PNG").classes("text-weight-medium")
                    ui.button("Export PNG", on_click=lambda: export_format("png")).props("outline no-caps")
            with ui.row().classes("justify-end w-full q-mt-md"):
                ui.button("Open output folder", on_click=lambda: _open_output_folder(state.result.output_dir) if state.result else None).props("flat no-caps")
                ui.button("Close", on_click=export_dialog.close).props("flat no-caps")


__all__ = ["APP_TITLE", "NICEGUI_AVAILABLE", "create_app"]
