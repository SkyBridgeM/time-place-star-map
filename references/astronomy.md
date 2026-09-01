# Astronomy Reference

## Coordinate/time model

The renderer uses the user’s local civil date/time and resolves it to UTC with an IANA timezone.

For historical dates, the IANA timezone database supplies historical UTC-offset and daylight-saving rules. An ambiguous DST fold must not be silently resolved.

For an ambiguous local clock time, set `event.fold: 0` or `event.fold: 1`. A matching `event.utc_offset` such as `+02:00` may instead select the unique side of the fold; it is still checked against, and never replaces, the IANA timezone. The renderer rejects unresolved ambiguous times and nonexistent civil times. `metadata.json` and `resolved-config.yaml` record the selected fold, offset, and UTC instant.

The default sky is topocentric for the observer location.

## Ephemerides

Preferred JPL ephemerides:

- `de440s.bsp` for 1849–2150 (small, modern, recommended for ordinary modern commemorative dates)
- `de440.bsp` for 1550–2650 when a date falls outside DE440s

The renderer intentionally does not auto-download the multi-gigabyte DE441 for very ancient/future dates. For dates outside the automatic range, require an explicit compatible ephemeris path or explain the limitation.

Record the chosen ephemeris in `metadata.json`.

## Stars

Use the Hipparcos catalog through Skyfield.

Default catalog limiting magnitude: `V <= 6.5`. Stars fainter than about magnitude 6 may not be visible to the unaided eye under ordinary observing conditions; this slightly deeper default is a print-design choice, not a literal naked-eye visibility claim.

Use catalog astrometry/proper motion through Skyfield rather than frozen hand-placed coordinates. Star density must remain natural; never add decorative filler stars.

## Constellations

Constellation stick figures are loaded from the pinned Stellarium Western sky-culture `index.json` source specified by the renderer.

The data is downloaded at runtime and cached; it is not vendored into this package.

Only line geometry is used. Do not display Stellarium artwork.

Default museum style:
- lines on
- boundaries off
- labels sparse
- label only constellations with enough visible geometry
- clip lines to the horizon circle

## Solar-system objects

Calculate at least:
- Sun
- Moon
- Mercury
- Venus
- Mars
- Jupiter
- Saturn

Use topocentric apparent altitude/azimuth for rendering.

The Sun is calculated even when not shown. Record its altitude so daylight/twilight is not misrepresented.

The Moon is calculated even when not shown. Record its illuminated fraction when available.

## Horizon/atmosphere

Default:
- geometric horizon: altitude >= 0°
- atmospheric refraction: off
- local terrain: not modeled
- weather/clouds: not modeled
- light pollution: not modeled

If the user asks for “what a human could literally see,” treat that as a separate visibility mode requiring assumptions about darkness, extinction, weather, Moon brightness, light pollution, and local horizon.

The renderer classifies the Sun altitude as `day` (>= 0°), `civil_twilight` (0 to -6°), `nautical_twilight` (-6 to -12°), `astronomical_twilight` (-12 to -18°), or `night` (< -18°). This classification is provenance, not a visibility filter.

## Projection

Use a zenith-centered azimuthal-equidistant projection of the visible hemisphere.

Let:
- `alt` = altitude
- `az` = azimuth measured North through East
- `r = (90° - alt) / 90°`

Observer-looking-up orientation:

```text
x = -r * sin(az)
y =  r * cos(az)
```

Thus:
- North = top
- East = left
- South = bottom
- West = right
- horizon = unit circle

N/E/S/W labels are a presentation option only; orientation remains fixed.

## Accuracy language

Say “astronomically computed/reconstructed” rather than “photographed” or “exactly what the eye saw.”

A one-hour uncertainty in local time changes sky orientation by roughly 15° due to Earth’s rotation, so preserve time uncertainty in metadata.
