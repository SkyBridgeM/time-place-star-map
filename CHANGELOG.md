# Changelog

## 1.3.1 — GUI Polish and Simpler Launch

- New GUI projects now start with empty date, local-time, and place inputs;
  missing values are validated before geocoding or rendering.
- Export actions reuse fresh preview PDF/SVG/PNG artifacts instead of
  rerendering through `StarMapEngine.export()`.
- GUI state and temporary render workspaces are isolated per browser session;
  project files do not persist temporary output paths.
- Simplified the project-file UI with New/Open/Save toolbar actions and
  dialogs rather than a permanent path field.
- Added one-click setup/start launchers for Windows, macOS, and Linux plus a
  dependency-aware `launch.py` entry point.
- Added a localhost default and explicit `--allow-remote` guard, and expanded
  core CI coverage to Python 3.14.

## 1.3.0 — Local GUI Release

- Added a browser-first NiceGUI local application with a quiet, print-first
  single-page workflow.
- Added an SVG-first preview with Fit/100%/zoom controls and PDF/SVG/PNG
  export actions.
- Added explicit multi-candidate location search, confirmation, and manual
  latitude/longitude/IANA-timezone adjustment.
- Added the thin GUI-independent `StarMapEngine` API, typed location/render
  models, expected error types, session caches, serialised render lock, and
  human-readable `.starmap` project I/O.
- Added optional GUI dependencies, CI, package/import smoke coverage, and
  GitHub-ready repository hygiene while preserving the v1.2 CLI and Skill
  workflow.

## 1.2.0

- Responsive, bleed-aware museum-style renderer and reproducible astronomy
  metadata. See the v1.2 history in the repository archive for details.
