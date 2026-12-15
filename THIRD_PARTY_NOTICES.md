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

The Stellarium team identifies the Western sky culture text and data as
CC BY-SA in its [pinned authorship and license notice](https://github.com/Stellarium/stellarium-skycultures/blob/014fbb5e59233d133c22f9811af96b67d05a95c9/western/description.md#license).
This project downloads the line definitions into the local runtime cache.
The example charts project visible segments from these definitions onto
the observer’s sky. The MIT license for the program does not replace those data terms.

No Stellarium illustration assets are used. The four decorative engraving
motifs in `time_place_star_map/studio/atlas.png` were generated with OpenAI
image generation for this project. The Milky Way shading is procedural.

## OpenStreetMap Nominatim

Optional one-shot geocoding when only a place name is supplied.

Providing coordinates skips the external place search.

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

`fontTools` checks character coverage and temporarily extracts selected local
font faces for text outlining. Font files remain on the user's system and are not downloaded,
vendored, or redistributed by this package.

## Native file export

Skia (through skia-python) draws the PNG and vector PDF. Pillow decodes texture layers. pypdf writes physical page and trim boxes and checks the resulting dimensions. These dependencies are installed from [requirements.txt](requirements.txt). See the [Skia license](https://skia.googlesource.com/skia/+/main/LICENSE) and the [skia-python project](https://github.com/kyamagu/skia-python).

The optional browser studio adds NiceGUI through `requirements-gui.txt` in the full repository. Each third-party package retains its own license.
