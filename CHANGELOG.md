# Changelog

## 2.0.0

- Rewrite the desktop engine in pure Rust (`starmap-core` + `starmap-cli`), linking directly inside the Tauri 2.0 macOS app and completely removing the bundled Python runtime, PyInstaller sidecar, loopback HTTP server, and C++ Skia/FreeType dependencies.
- Shrink the Apple Silicon macOS DMG from 62.22 MiB to 16.08 MiB (25.23 MiB `.app`), reducing Mach-O signing targets from 106 to 1 single executable and cutting idle RSS roughly in half (~253–272 MiB).
- Add four new pure-vector editions—**Folio** (ink-on-paper letterpress colophon), **Oriental** (vertical Chinese scroll with automatic English horizontal fallback), **Horizon** (split-field horizon crossover), and **Meridian** (asymmetric Swiss constructivist poster)—expanding Studio to 8 editions × 12 palettes (96 combinations) with an 8-edition comparison gallery.
- Add instant bilingual **English / Chinese UI** switching (`EN / 中文`) in the Studio header with system-locale auto-detection, persistent preference, and live macOS window title and native menu bar localization.
- Implement native Rust astronomy (NAIF DAF/SPK Type 2 DE440s, Hipparcos, Stellarium, IAU 2006 + 2000B nutation, relativistic aberration and deflection, embedded cross-platform IANA TZDB), procedural 5050² Milky Way generation, `rustybuzz` + `ttf-parser` vector text outlining (with improved Chinese pause-punctuation line balancing), `tiny-skia` 4000 px PNG rasterization, and single-pass `pdf-writer` prepress PDF output with explicit `MediaBox`/`BleedBox`/`TrimBox` and `/PrintScaling /None`.
- Keep full backward compatibility with `schema_version: "1.4"` `.starmap` projects (1.4.0–1.9.0) and preserve explicit opt-in privacy boundaries for online OpenStreetMap search and concurrent SHA-256-verified astronomy/CJK font downloads.

## 1.9.0

- Ship StarMap Studio for macOS on Apple Silicon as an unsigned, unnotarized DMG. The Tauri shell opens `.starmap` files, offers native Open, Save and Save As dialogs, and manages the bundled Python engine. Windows scripts and CLI remain available while an installer is planned.
- Add Amber, Plum, Frost, Moss, Sunset and Gold after the existing six palettes. All four editions support all 12 choices, with contrast tests for all 48 combinations.
- Preserve manual dedication line breaks in the preview, saved projects and PNG, PDF and SVG exports. Normalize Windows line endings and retain automatic wrapping, the 160-character limit and the three-line maximum.
- Download optional Chinese fonts with up to three concurrent jobs, mirror selection, failover, per-file progress and SHA-256 verification.
- Replace NiceGUI with FastAPI and Uvicorn. Check host and origin, authenticate desktop API and texture requests with a session token, and stop the loopback engine when the desktop app exits.
- Parse Hipparcos with NumPy instead of pandas, use tzfpy for offline time zones and reuse astronomy verification results until files change. Exclude fontTools from the desktop bundle while retaining Matplotlib’s Python dependencies.
- Share server-side SVG, PNG and PDF export. Render textures in strips and embed high-quality JPEG textures in Celestial PDFs.
- Restore and verify packaged symlinks, verify the DMG and include FastAPI, Uvicorn and tzfpy license files. Keep project schema `1.4` and test imports through 1.9.0.

## 1.8.1

- Require explicit online geocoding. Offline misses stay local in Studio, CLI and Python, including legacy auto mode. Use --online for plain configurations or mode="online" for SDK searches.
- Verify cached CJK font contents, report font errors separately, and refresh all edition layouts after font changes. Retry expired Celestial preview textures once.
- Include four font-family OFL notices in the wheel and standalone Skill. Keep project schema 1.4.

## 1.8.0

- Tiered Celestial Milky Way rendering (`thumb` 640 px for four-edition compare, `preview` 1200 px for Studio stage, `print` 5050 px for PNG, PDF and SVG export) with bounded texture caching and content-addressed binary `/studio/texture/<token>` delivery. SVG export upgrades to the full 5050 × 5050 print texture on demand so low-resolution previews never contaminate print output.
- Added structured astronomy cache inspection (`cache_status`, `prepare_data`), stage-by-stage progress reporting (checking, probing, downloading, verifying, ready), Studio offline status indicator with retry, and corruption protection that preserves valid cached files.
- Bundled a Public Domain / CC0 offline common-cities gazetteer (`cities.json`) supporting Chinese/English names, aliases, administrative regions, coordinates, IANA time zones and homonymous city disambiguation. Studio searches offline first and only contacts OpenStreetMap Nominatim when explicitly requested by the user.
- Bundled seven static SIL OFL 1.1 Latin fonts (`Bodoni Moda`, `EB Garamond`, `Inter`, `IBM Plex Mono`, 1.56 MB total) for consistent cross-platform typography, added four curated `studio.font_style` presets (`default`, `classic_serif`, `calligraphy`, `modern_sans`) with live word-only preview, and added an optional SHA-256-verified open Chinese font pack downloader (`FandolSong-Bold`, `FandolKai`, `LXGW Neo ZhiSong`, `Source Han Serif/Sans`, `LXGW WenKai Lite`).
- Kept project schema 1.4 and all existing features, framing controls and export contracts.

## 1.7.1

- Automatically rank DE440s, Hipparcos and Stellarium mirrors per file using parallel range probes. Reuse rankings for 24 hours, retry other mirrors on failure and verify SHA-256 before replacing cached data. Keep `TPSM_MIRROR=cn` as a fixed-order override.
- Restore immediate frame sizing and mat changes on fixed paper. Keep the artwork and exported print unchanged.
- Restore date and time choices, year navigation and leap-day selection by separating the picker grid from preview layout.
- Run all four Studio regressions plus fixed-paper and date/time checks in CI. Verify astronomy inputs and both installed image atlases. Keep project schema 1.4.

## 1.7.0

- Preview the current print on a light or dark wall with four finishes and a variable mat. Keep trim, bleed and all exports independent of framing.
- Add nine original generated motifs to Museum. Fit engravings and captions around visible star groups, horizon boundaries and other plates.
- Share Chinese, English and bilingual labels between all editions, live edits, Studio notes and optional PDF page two. Preserve the classic layout and four motifs for older projects.
- Keep schema 1.4. Include both reading and language modules and the new atlas in the standalone skill.

## 1.6.0

- Draw an enlarged lunar disk in all four editions using topocentric illumination and the projected bright limb. Keep below-horizon bodies off the artwork.
- Add Studio sky notes and an edition-specific symbol legend. Share them with an optional Chinese PDF page via `print.reading_page`. Preserve the default single page, trim, bleed and 1.4 schema.
- Distinguish daylight, three twilight intervals and night independently of the Sun switch. Check polar day and night over the local civil date and show TWILIGHT in Editorial.
- Check lunar geometry against JPL Horizons and published phase times. Exercise old projects, display switches and all three downloads in Chrome.

## 1.5.0

- Reuse up to eight sky projections across layouts and file exports. Keep daylight and visible bodies independent of display switches.
- Update the printed location, title and message after 120 ms of idle input. Reuse print outlines, reject stale results and block export until validation succeeds.
- Select Chinese fonts by layout and text role. Check individual collection faces for drawable glyphs and preserve Latin runs.
- Compare four rendered layouts at the current trim size, then select one to edit. Preserve per-layout inks, wording, options and the 1.4 project schema.

## 1.4.3

- Reserve space for dates, times and coordinates in all four layouts. Fit tracked Museum place names and wrap long messages across up to three lines.
- Check custom lettering at the final trim size, excluding bleed. Studio and file exports flag text below 8 pt and keep the full input for editing.
- Show the Museum engraving caption control only when engravings are enabled. Archive retains its independent star and body labels.
- Remember which Shanghai example fields are untouched when reopening a Studio project. Recognize older defaults at the original sample event.
- Choose DAY SKY or NIGHT SKY in Editorial using the apparent solar centre at the geometric horizon, independently of the Sun marker. Explain daylight charts in Studio.

## 1.4.2

- Generate PNG or print PDF directly from an Agent Skill, YAML, JSON or a saved Studio project. No browser is needed for file generation.
- Share all four layouts, palettes, star calculations and native PNG/PDF export between Studio and the skill. PNG exports now have a 4000 px long edge.
- Use a 20-year picker, direct time entry and accelerated scrolling. Clarify the 3 mm print margin.
- Save the Studio 1.4 project schema and open projects from 1.4.0 and 1.4.1. The command line now expects Studio settings. See [the example](examples/example-config.yaml).

## 1.4.1

- Make Studio the sole web editor.

## 1.4.0

- Introduce Museum, Editorial, Celestial and Archive with six adjustable inks per edition, frame sizes, project files and PDF, SVG and PNG export.
