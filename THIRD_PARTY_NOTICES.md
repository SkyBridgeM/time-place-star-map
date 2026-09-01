# Third-party data notices

This package contains original workflow/code/instructions, but it intentionally does **not** vendor the large astronomy datasets it uses.

On first render, the code may download/cache data from these upstream projects.

## JPL Development Ephemerides

Used for solar-system positions through Skyfield.

Typical files:
- DE440s
- DE440

Source: NASA/JPL Solar System Dynamics / NAIF distribution.

## Hipparcos catalog

Used for stellar astrometry and visual magnitudes through Skyfield's Hipparcos loader.

Upstream mission/data: ESA Hipparcos.
Skyfield obtains the catalog from its configured public catalog source.

## Stellarium sky culture data

Used only for Western constellation stick-figure line definitions.

Pinned runtime source:
- repository: `Stellarium/stellarium-skycultures`
- path: `western/index.json`
- commit: `014fbb5e59233d133c22f9811af96b67d05a95c9`

The upstream Stellarium sky-culture repository is distributed under AGPL-3.0. This package does not vendor that file; it downloads it into the local runtime cache when needed.

No Stellarium illustration assets are used.

## OpenStreetMap Nominatim

Optional one-shot geocoding when only a place name is supplied.

If the user/Codex already knows reliable latitude/longitude, prefer supplying them directly and skip external geocoding.

This release calls the Nominatim place-name endpoint only; it does not bundle
OpenStreetMap map tiles or display an OSM tile layer. Any use or redistribution
of OSM-derived geocoding results remains subject to the OpenStreetMap
Foundation attribution requirements and the Nominatim usage policy. If a
future map provider or tile layer is added, its required attribution must be
shown in that UI. Those attribution obligations do not turn the computed
astronomical artwork into OSM data.

## Fonts

No font files are included or redistributed.

## FontTools

`fontTools` is used only to inspect installed font cmap tables before text is
rendered. Font files remain on the user's system and are not downloaded,
vendored, or redistributed by this package.

## pypdf

The renderer uses the pinned `pypdf` package only after Matplotlib writes the
vector PDF. It sets the PDF `MediaBox` and explicit `TrimBox` for bleed-aware
print output; it does not rasterise the artwork. See `requirements.txt` for
the exact version used by this Skill.

## Python dependencies

The core runtime pins Skyfield, NumPy, pandas, Matplotlib, geopy,
timezonefinder, tzdata, PyYAML, fontTools, and pypdf in `requirements.txt`.
The optional local browser GUI adds NiceGUI (and its transitive web-server
dependencies) through `requirements-gui.txt`; those packages are third-party
software with their own licenses and are not part of the project's private
code/data license. `requirements.lock` records the core/test environment;
NiceGUI is intentionally isolated as an optional layer so CLI/Skill users do
not install it.
