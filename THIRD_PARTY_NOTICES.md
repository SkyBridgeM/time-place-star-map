# Third-party data notices

This package contains original workflow/code/instructions, but it intentionally does **not** vendor the large astronomy datasets it uses.

On first render, the code may download/cache data from these upstream projects.

## JPL Development Ephemerides

Used for solar-system positions through Skyfield.

Typical files:
- DE440s
- DE440

DE440s is available from [NASA/JPL SSD](https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp) and [NAIF](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp).

## Hipparcos catalog

Used for stellar astrometry and visual magnitudes from the verified Hipparcos catalog.

Upstream mission/data: ESA Hipparcos.
The application reads ESA I/239 via [CDS](https://cdsarc.cds.unistra.fr/ftp/cats/I/239/hip_main.dat) and [Harvard VizieR](https://vizier.cfa.harvard.edu/ftp/cats/I/239/hip_main.dat). Automatic and mainland modes also use [China-VO](http://vizier.china-vo.org/ftp/cats/I/239/hip_main.dat) over HTTP. All copies must match the same SHA-256 for the uncompressed `hip_main.dat` file.

`58ceabb104d647160d9437ce6e513a02a036bb4ad9f8879a5a22fd52943616e0`

## Stellarium sky culture data

Used only for Western constellation stick-figure line definitions.

GitHub Raw, jsDelivr and [JSDMirror](https://github.com/jsdmirror/JSDMirror) serve the same pinned file.

Pinned runtime source:
- repository: `Stellarium/stellarium-skycultures`
- path: `western/index.json`
- commit: `014fbb5e59233d133c22f9811af96b67d05a95c9`

The Stellarium team identifies the Western sky culture text and data as
CC BY-SA in its [pinned authorship and license notice](https://github.com/Stellarium/stellarium-skycultures/blob/014fbb5e59233d133c22f9811af96b67d05a95c9/western/description.md#license).
This project downloads the line definitions into the local runtime cache.
The example charts project visible segments from these definitions onto
the observer’s sky. The MIT license for the program does not replace those data terms.

No Stellarium illustration assets are used. The four decorative engraving
motifs in `time_place_star_map/studio/atlas.png` were generated with OpenAI
image generation for this project. The Milky Way shading is procedural.

For 1.7, OpenAI image generation produced a new three-by-three sheet of white
copperplate-style line drawings on black from a text prompt, without reference
images. The project includes this sheet as `time_place_star_map/studio/seasons.png`
under the project MIT license. Rows show Leo, Lyra and Taurus, Scorpius,
Carina (a sailing ship) and Pavo, then Phoenix, Dorado and Aquila. The renderer
extracts each motif as a luminance mask and applies the selected ink. No
third-party illustration or font files were added.

## Offline common cities gazetteer

`time_place_star_map/studio/cities.json` (v1.0.0) is a curated factual gazetteer of common world and Chinese cities with Chinese/English names, administrative divisions, decimal coordinates, and IANA time zones, derived from [Natural Earth Populated Places](https://www.naturalearthdata.com/) (Public Domain) and the [IANA Time Zone Database](https://www.iana.org/time-zones) (Public Domain), distributed under CC0-1.0 / Public Domain.

The original upstream snapshot dates and row-level transformations were not recorded for gazetteer 1.0.0. The version refers to the bundled selection, not an upstream release.

## Offline time zones

[tzfpy 2.2.0](https://github.com/ringsaturn/tzfpy) uses tzf-rs for offline lookup.
The code is MIT licensed, copyright (c) 2022 ringsaturn. Its simplified
[time zone boundary data](https://github.com/ringsaturn/tzf-dist/blob/main/LICENSE_DATA)
is distributed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
and derives from [Timezone Boundary Builder](https://github.com/evansiroky/timezone-boundary-builder)
and © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
The desktop bundle includes the wheel's LICENSE and NOTICE in licenses/tzfpy.

## OpenStreetMap Nominatim

Optional one-shot geocoding only on explicit online lookup. Offline misses do not trigger a request.

Providing coordinates skips the external place search.

This release calls the Nominatim place-name endpoint only; it does not bundle
OpenStreetMap map tiles or display an OSM tile layer. Any use or redistribution
of OSM-derived geocoding results remains subject to the OpenStreetMap
Foundation attribution requirements and the Nominatim usage policy. If a
future map provider or tile layer is added, its required attribution must be
shown in that UI. Those attribution obligations do not turn the computed
astronomical artwork into OSM data.

## Fonts

### Bundled Latin fonts (SIL OFL 1.1)

To keep Latin headlines, dates, coordinates, and instrument numerals consistent across macOS, Windows, and Linux, `time_place_star_map/studio/fonts/` bundles seven static TTF files under the **SIL Open Font License 1.1**:
- **Bodoni Moda** (Regular, Bold) — Owen Earl / Indestructible Type
- **EB Garamond** (Regular, Italic) — Georg Duffner & Octavio Pardo
- **Inter** (Regular, Bold) — Rasmus Andersson
- **IBM Plex Mono** (Regular) — IBM Corp.

The four complete notices are distributed in `studio/fonts/` beside the corresponding binaries. Source texts retrieved on 2026-12-18 from Google Fonts: [Bodoni Moda](https://github.com/google/fonts/blob/main/ofl/bodonimoda/OFL.txt), [EB Garamond](https://github.com/google/fonts/blob/main/ofl/ebgaramond/OFL.txt), [IBM Plex Mono](https://github.com/google/fonts/blob/main/ofl/ibmplexmono/OFL.txt), [Inter](https://github.com/google/fonts/blob/main/ofl/inter/OFL.txt). The shipped Inter 4.001 binaries carry “Copyright 2016 The Inter Project Authors (https://github.com/rsms/inter)”. The upstream notice also names 2020. Binary metadata records Bodoni Moda 2.005, EB Garamond 1.003 and IBM Plex Mono 2.3. The exact static font build commands were not recorded.

### Optional cached Chinese open-source font pack

Studio can optionally download and SHA-256-verify seven static Chinese fonts into the local cache (`<cache_dir>/fonts/`) without bundling them in Git or the Skill archive:
- **Source Han Serif SC** (Heavy) and **Source Han Sans SC** (Regular, Medium) — Adobe, **SIL OFL 1.1**
- **LXGW Neo ZhiSong** and **LXGW WenKai Lite** (Regular) — LXGW, **SIL OFL 1.1**
- **FandolSong-Bold** and **FandolKai-Regular** — Fandol / CTAN, **GPLv3 with Font Exception** (permits commercial and personal embedding/outlining in exported PDF/SVG/PNG without affecting the MIT license of the application)

When the optional Chinese font pack is not downloaded, Studio falls back to local system fonts. Users relying on local system fonts should check each installed font's license for commercial use.

## Desktop v2.0 (Pure-Rust engine)

The macOS desktop application (v2.0.0+) is built with [Tauri](https://github.com/tauri-apps/tauri) (MIT / Apache-2.0) and links the pure-Rust `starmap-core` library directly with zero bundled Python runtime or C++ Skia dependency. Key Rust crates and data attributions (see `rust/starmap-core/licenses/` for full texts):
- **Astronomy & time tables**: IAU 2006/2000B coefficients, IERS daily ΔT, and leap-second tables derived from [Skyfield](https://rhodesmill.org/skyfield/) (MIT, Brandon Rhodes).
- **Offline time zone boundaries**: `rust/starmap-core/data/zones.bin.gz` is derived from [Timezone Boundary Builder](https://github.com/evansiroky/timezone-boundary-builder) / [tzf-dist](https://github.com/ringsaturn/tzf-dist/blob/main/LICENSE_DATA) and © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), licensed under **ODbL 1.0**; cross-platform civil time rules use the Public Domain IANA Time Zone Database.
- **Procedural Milky Way compatibility**: PCG64/SeedSequence and bicubic resampling formulas acknowledge [NumPy](https://numpy.org/) (BSD-3-Clause), PCG (MIT/Apache-2.0), and [Pillow](https://python-pillow.org/) (MIT-CMU).
- **Typography & export**: `rustybuzz` (MIT), `ttf-parser` (MIT / Apache-2.0), `tiny-skia` (BSD-3-Clause), `pdf-writer` (MIT / Apache-2.0), `png` / `jpeg-encoder` / `jpeg-decoder` (MIT / Apache-2.0; *this software is based in part on the work of the Independent JPEG Group*).

## Legacy browser studio & Python CLI

Browser installations and the Python Agent Skill use [FastAPI](https://github.com/fastapi/fastapi) (MIT), [Uvicorn](https://github.com/Kludex/uvicorn) (BSD-3-Clause), [Skyfield](https://rhodesmill.org/skyfield/) (MIT), [tzfpy](https://github.com/ringsaturn/tzfpy) (MIT + ODbL data), Skia (`skia-python`), Pillow, and `pypdf` installed from [requirements.txt](requirements.txt) and [requirements-gui.txt](requirements-gui.txt). Each third-party package retains its own license.
