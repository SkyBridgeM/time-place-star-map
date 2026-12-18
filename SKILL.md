---
name: time-place-star-map
description: Create a printable star map or night-sky poster for a specific date, local time and place. Use for commemorative sky art, personal gifts, 星图, 星空纪念画, or exporting a Studio .starmap project as PNG, SVG or PDF.
license: MIT
---

# Time & Place Star Map

Render the sky with the local Python generator. It shares the four Studio editions and the PNG/SVG/PDF exporter with the web app. Use paths relative to this directory and write deliverables to the user's workspace. No browser or web server is needed.

## Resolve the moment

- Use the supplied Studio project if present. Otherwise collect only missing date, local time and place. Do not infer a time from an occasion. For an agreed approximation, set `event.time_precision: approximate`.
- Use reliable coordinates and an IANA time zone when available. Missing coordinates trigger an offline city search. Only use `--online` for a plain configuration when the user explicitly requests sending the query to Nominatim. For private locations prefer coordinates. When multiple candidates match, clarify the location, then supply coordinates. For repeated or skipped times, follow [astronomy](references/astronomy.md).
- Use [the example](examples/example-config.yaml) as a schema. Replace every sample value with the actual observation. Quote dates and clock times in YAML. Keep the request file in temporary storage.

## Design and export

Choose the requested [edition and colours](references/design.md). Default to Museum, its original palette and A2 portrait. Omit unspecified personal text. Never add invented names or dedications. Use [print settings](references/print.md) for paper sizes and trim.

On minimal Debian/Ubuntu systems, install the Skia runtime libraries and fonts with `sudo apt-get install libegl1 libgl1 libfontconfig1 fonts-dejavu-core fonts-noto-cjk`.

Use an existing environment with the dependencies, or create a virtual environment with Python 3.12–3.14 and install `python -m pip install -r requirements.txt`. First render downloads and caches astronomy data. A local font covering the requested script is required.

```sh
python scripts/generate.py --config REQUEST.yaml --format png --output OUTPUT_STEM
```

- Replace the paths with the actual request or Studio project and an unused output stem. Use `png` for viewing or sharing, `pdf` for printing, `svg` for outlined vector artwork, and `both` for PNG plus PDF.
- Set `studio.language` to `zh`, `en`, `both` or `classic` for generated wording. Preserve personal text verbatim. Use `studio.options.expanded: true` for the larger Museum collection. Frame settings are preview only.
- For an optional sky reading and legend on PDF page two, use `print.reading_page: true`. Preserve saved project settings. New projects default to one page. PNG and SVG remain artwork only. Positions describe geometric altitude and azimuth without atmospheric refraction.
- Read the returned paths. Check the artwork for clipped or missing text, contrast and legibility. The generator checks file dimensions and PDF trim. If data or font loading fails, report the missing prerequisite instead of fabricating a sky.
- Deliver only the requested PNG, SVG or PDF files, with an inline image when supported. Mention an approximate time if used. Keep configs, logs, and intermediate assets out of the delivery.
