# Time & Place Star Map

Renderer/schema release: `1.3.0`.

A local browser GUI and reusable Codex skill for creating an astronomically grounded, museum-style star map for a specific **date, local time, and place**.

It is designed for physical printing and framing, not for AI-generated “space art.”

Enter a date, time, and place, confirm the coordinates, and get a scientifically
computed, print-ready museum-style sky. The GUI is the ordinary v1.3 entry
point; the CLI and Codex Skill remain available for repeatable or advanced
workflows.

![Example star map](docs/images/star-map-example.png)

![Local GUI](docs/images/gui-screenshot.png)

## What is included

- `SKILL.md` — Codex instructions
- `scripts/render_star_map.py` — astronomy + layout + SVG/PDF/PNG exporter
- `scripts/preflight.py` — environment check
- `scripts/validate_skill.py` — package/frontmatter check
- `assets/museum-style.yaml` — default visual system
- `examples/example-config.yaml` — request schema/example
- `references/` — astronomy, design, and print requirements
- `agents/openai.yaml` — optional Codex skill UI metadata
- `requirements.lock` — full CPython 3.14 environment lock used for repeatable renders/tests (including pinned `pypdf` for PDF boxes)
- `requirements-dev.txt` — runtime pins plus pytest for the offline core test suite
- `tests/test_core.py` — projection, time, typography, layout, config, collision and sanity tests
- `time_place_star_map/` — GUI-independent Engine API, models, errors, and NiceGUI page
- `app.py` — browser-first local GUI launcher
- `requirements-gui.txt` — optional NiceGUI dependency layer

Large external astronomy datasets are deliberately not bundled. They are downloaded into a cache on first real render.

See `RUN_WITH_CODEX.md` for a copy-paste handoff prompt.

## GUI Quick Start

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows:     .venv\\Scripts\\activate
python -m pip install -r requirements-gui.txt
python app.py
```

Open the local address shown in the terminal. Browser mode is the stable
default; `python app.py --native` is an optional NiceGUI native window when
available. The GUI keeps only essential inputs on the home page: date, time,
place, print size, optional custom message, and Generate/Export. Advanced
visibility and print switches are folded away.
After any edit, the previous preview is marked stale and Export stays disabled
until Generate preview runs again; Save always records the current form values.

Place-name resolution is explicit rather than per-keystroke. A search can
return several candidates (for example, multiple places named Cambridge),
which must be confirmed. The location dialog provides a dependency-free manual
calibration path for latitude, longitude, and IANA timezone; this remains
reliable when an interactive map provider is unavailable.

## Fastest way to hand this to Codex

Unzip the folder and tell Codex something like:

> Read `time-place-star-map/SKILL.md`. Install its requirements in an isolated environment if needed. Then use the skill to make a star map for my specified date, local time and place. Ask me only for missing required values and whether I want custom text. Render and inspect the preview before giving me the print PDF/SVG.

Codex should follow the skill and do the setup itself.

## Manual setup

```bash
cd time-place-star-map
bash scripts/bootstrap.sh
# or manually create a venv and install requirements.txt
python scripts/preflight.py --config examples/example-config.yaml
python scripts/render_star_map.py --config examples/example-config.yaml
# optional core checks
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
```

## What it is

This is a deterministic astronomy and print pipeline: Skyfield/JPL and the
Hipparcos catalog supply positions, Stellarium constellation line data supplies
stick figures, and the museum visual system turns them into a vector SVG and
PDF. It is print-first, supports A4/A3/A2/A1 and validated custom portrait
sizes, and does not use AI-generated astronomical positions, astrology,
telemetry, or automatically written personal copy.

## Print & Export

PDF is the default print deliverable, SVG is the authoritative editable/archive
master, and PNG is a preview/digital copy. `print.bleed_mm` extends the document
canvas while keeping the trim explicit; the PDF records MediaBox and TrimBox.
The GUI shows finished dimensions in plain language rather than exposing
renderer internals.

## Location Accuracy

If a place name is provided, the GUI/Engine may send it to the configured
Nominatim service. Results are cached for the current session and are never
looked up on every keypress. You can avoid network geocoding completely by
providing latitude, longitude, and an IANA timezone; DST folds and nonexistent
local civil times are rejected or require explicit selection.

## Astronomy Accuracy

The map is an astronomically computed geometry map above the geometric horizon,
not a photograph or a naked-eye visibility simulation. It does not model
weather, terrain, clouds, light pollution, or the appearance of a particular
print process. First-run JPL, Hipparcos, and constellation data may be cached
from their upstream sources.

## CLI / Codex Skill

Existing CLI usage remains supported:

```bash
python scripts/preflight.py --config examples/example-config.yaml
python scripts/render_star_map.py --config examples/example-config.yaml
```

For repeatable integrations, use the thin API:

```python
from time_place_star_map.engine import StarMapEngine

engine = StarMapEngine()
locations = engine.search_locations("Cambridge")
resolved = engine.resolve_location(locations[0])
config = engine.apply_location(engine.new_project(), resolved)
preview = engine.generate_preview(config)
exports = engine.export(config, formats=["pdf", "svg", "png"])
```

`.starmap` files are a human-readable YAML wrapper around the same config and
can be saved/loaded by `StarMapEngine.save_project` and `load_project`.

## Installation

Core/CLI reproducibility is pinned by `requirements.txt` and
`requirements.lock`. Install `requirements-gui.txt` only when using the local
GUI; it layers NiceGUI on top of the core requirements. `requirements-dev.txt`
adds pytest for offline tests. Python 3.12+ is recommended (the checked
environment is CPython 3.14).

## Data & First-run Downloads

Large astronomy datasets are deliberately not bundled. A first real render may
download DE440s/DE440, Hipparcos, and pinned Stellarium constellation data into
the platform cache. Keep the cache outside the repository. A configured local
JPL BSP can be supplied for supported historical/future ranges.

## Privacy / Network Use

There is no account, cloud sync, telemetry, analytics, or location database.
Only explicit place searches may send the entered place string to Nominatim;
direct coordinates and timezone skip that request. Astronomy data downloads go
to the local cache and use their upstream public URLs.

## Testing

```bash
python scripts/validate_skill.py .
python -m pytest -q tests
python -m compileall -q time_place_star_map app.py scripts
```

CI runs validation, offline/core tests, and import/application-construction
smoke checks without forcing astronomy data downloads.

## Project Structure

The existing `scripts/render_star_map.py` remains the authoritative renderer.
`time_place_star_map/engine.py` is a thin public boundary used by `gui.py` and
other local integrations. `assets/museum-style.yaml` remains the single visual
system source. `output/`, local caches, virtual environments, and generated
personal files are ignored by Git.

## Third-party Data

See `THIRD_PARTY_NOTICES.md` for JPL, Hipparcos, Stellarium, OpenStreetMap
Nominatim, fonts, and Python dependency notices. No third-party font files are
bundled.

## License

This is a private repository and intentionally has no project-level open-source
LICENSE in this release. Third-party notices remain separate and accurate.
