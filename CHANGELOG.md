# Changelog

## 1.4.1 — Studio only

- Retire the previous web editor. Studio still imports observations and text
  from earlier projects. CLI and engine rendering remain available.

## 1.4.0 — Print studio

- Make the interactive designer the default local app. Preserve the classic
  editor at /classic and keep its CLI and renderer schema compatible.
- Compute all four editions from user-selected local time, coordinates and
  timezone. Place decorative engravings only in visible constellation regions.
- Support project download and restore, separate ink sets, print frame sizes,
  bleed, custom labels, PDF/SVG and PNG previews.
- Bundle studio UI and engraving assets with the wheel.

## 1.3.2 — Project and location reliability

- Follow confirmed location changes in automatic print labels. Preserve custom labels
  and report the actual observation location separately in accuracy.txt.
- Keep approximate times through project edits. Offer both UTC offsets for
  repeated local times and reset obsolete choices when the moment changes.
- Warn before discarding unsaved work, including after preview generation.
- Bundle the starter project and both style files in installed wheels.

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
