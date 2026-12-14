---
name: time-place-star-map
description: Reconstruct the astronomically grounded visible sky for a user-specified date, local time, and place, then render it as a restrained, print-first commemorative star map. Use for anniversaries, trips, weddings, births, historical moments, or any specific time-and-place sky. Prioritize real astronomical computation, vector SVG/PDF output, museum-style restraint, physical print quality, and user-controlled personalization. Never invent astronomical positions, event details, or personal messages.
---

# Time & Place Star Map

Application release: `1.4.0` · renderer/schema release: `1.3.0`.

Create a scientifically grounded, print-ready commemorative star map for a **specific date, local time, and place**.

Birth is only one possible use case. Never describe the skill itself as a “birth star map” skill.

The pipeline is:

**real sky data → astronomical projection → restrained graphic design → print master**

## Hard rules

- Astronomical geometry must come from deterministic calculation/catalog data, never AI image generation.
- The authoritative master is vector-first: SVG and PDF. PNG is a preview/alternate export.
- Never invent a date, time, place, coordinate, timezone, dedication, poem, quotation, romantic sentence, name, or personal caption.
- If custom text has not been decided, ask whether the user wants it. If they say no, remove the message block entirely; never leave a placeholder.
- Calculation metadata and display metadata are separate. Exact coordinates/timezone may be used for calculation without being printed.
- Configuration is resolved once, in this order: selected `style_preset` defaults → request overrides → `resolved-config.yaml`. New-style requests default to `framed`; `archive` is the exact visual baseline in `assets/museum-style.yaml`. A legacy request with a `poster` section and no explicit preset defaults to `archive` for compatibility. Do not reintroduce renderer-only defaults.
- Print dimensions are resolved once from `print.paper_size`: `A4`, `A3`, `A2`, `A1`, or `custom` with positive `width_mm`/`height_mm` in the finished trim. Custom portrait ratios must be `0.60 <= width_mm / height_mm <= 0.80`; extreme ratios fail clearly.
- An ambiguous IANA local time requires `event.fold: 0|1` or a matching `event.utc_offset`; a nonexistent civil time always fails. Record the chosen fold, UTC offset, and UTC time.
- Default visual direction is **astronomical romance through restraint**: quiet framed archive-like, black-and-white, generous negative space.
- This is astronomy, not astrology. Do not add horoscope/natal-chart interpretation unless separately requested.
- Do not copy The Night Sky branding, logos, proprietary wording, or an exact commercial template. Its high-level restraint and commemorative-product philosophy may be used as design reference.

## Collect only missing inputs

Required for an exact moment:

1. date
2. local time
3. place

Also establish:

4. intended print size; use A2 portrait only when the user explicitly has no preference
5. whether custom text is wanted

If time is unknown, explain that the sky rotates roughly 15° per hour and do not silently choose a time. Offer an explicitly approximate chart instead.

Do not ask the user for latitude/longitude if a reliable resolver can obtain them. If place resolution is ambiguous, ask.

## Default framed presentation

Unless the user asks otherwise:

- portrait
- the `framed` preset with the approved quiet commemorative hierarchy
- near-black background
- white/gray-white stars
- circular zenith-centered visible hemisphere
- catalog limiting magnitude `V <= 6.5` by default
- real magnitude-driven star sizes
- thin subdued constellation lines
- sparse constellation labels
- sparse bright-star labels
- subtle visible-planet labels
- Moon calculated and subtly plotted when above horizon
- Sun calculated but hidden by default
- no legend
- no N/E/S/W labels
- no coordinate grid
- no IAU constellation boundaries
- no photographic Milky Way texture
- coordinates hidden
- timezone hidden
- title `NIGHT SKY`, removable/customizable
- custom message only when explicitly supplied/approved

When in doubt, remove information rather than add decoration.

## Execution workflow

1. Read `references/astronomy.md`, `references/design.md`, and `references/print.md` when doing a real render.
2. Gather only missing user inputs.
3. Create a request YAML based on `examples/example-config.yaml`. Select `style_preset: framed`, `minimal`, or `archive`, then add only the `visual` overrides you need. New requests may use `display_metadata`, `astronomy`, and `print`; legacy `poster` fields remain compatible.
4. Prefer user-supplied coordinates/timezone when available. Otherwise let the renderer resolve the place through Nominatim + timezonefinder. If external geocoding is unavailable, resolve the coordinates with available tools and write them into the config rather than guessing.
5. Use an isolated Python environment when practical and install `requirements.txt`.
6. Run:

   `python scripts/render_star_map.py --config <request.yaml>`

7. The first astronomical run may download and cache public astronomy data. Do not replace failed downloads with invented data.
8. Inspect `star-map-preview.png` visually at least once before final delivery. Check composition, clipping, label density, text rendering, and the progressive-discovery hierarchy.
9. For a size comparison, render the same event at A4/A2/A1 and representative custom sizes (for example 400×600 mm and 500×700 mm), plus a message variant. Compare physical balance and reopen the PNGs; adjust only responsive presentation metrics when needed.
10. If the preview looks like a classroom chart, software screenshot, or AI space wallpaper, revise the config/style and rerun.
11. Deliver SVG, print PDF, preview PNG, `metadata.json`, `resolved-config.yaml`, and `accuracy.txt`.

## Reliability gates

- Use `requirements.txt` (or `requirements.lock`) in an isolated environment. Metadata records Python, renderer, Skyfield, Matplotlib, fontTools, astronomy-data hashes, and the pinned constellation commit.
- Font selection checks OpenType/TrueType `cmap` coverage for every character in artwork text, including Han, kana, and Hangul. Never bundle or download fonts; fail clearly if no installed font covers the text.
- Typography uses fourth-root physical area scaling with per-role min/max clamps. Custom-message layout is measured from rendered text; a message that cannot fit the safe area fails explicitly and is never rewritten.
- Labels use rendered bounding-box collision checks. Celestial anchors stay fixed; after trying offsets, lower-priority labels may be omitted.
- `print.bleed_mm` is implemented in the document dimensions: background extends into bleed, trim size remains explicit, and the safe artwork area is trim-relative. Crop marks are off unless explicitly requested (and require bleed).
- Print PDF `MediaBox` describes the document including bleed and `TrimBox` describes the finished trim; SVG and PNG dimensions describe the document canvas. Resolved configuration records preset/custom mode, trim/document dimensions, PDF boxes, and expected PNG pixels.
- A4 is the museum visual baseline, not a pixel master. Responsive metrics derive from resolved trim width/height: typography keeps fourth-root trim-area scaling and role clamps; circle sizing responds gently to portrait ratio; stars/markers/lines receive only a capped low-exponent detail adjustment and A4 is exactly 1.0.
- Metadata defaults to filenames, source IDs, versions, and hashes. Absolute paths and geocoder detail are debug-only.
- Record twilight state (`day`, `civil_twilight`, `nautical_twilight`, `astronomical_twilight`, or `night`). This is an astronomical geometry map, not a naked-eye visibility simulation.

## Rendering commands

Optional one-command environment bootstrap on macOS/Linux:

`bash scripts/bootstrap.sh`

Preflight:

`python scripts/preflight.py --config <request.yaml>`

Render:

`python scripts/render_star_map.py --config examples/example-config.yaml`

Validate the skill package:

`python scripts/validate_skill.py .`

## Local GUI

The v1.4.0 browser-first GUI is the normal entry point for people who do not
need Codex. On Windows or macOS, run the platform Setup launcher once and the
Start launcher thereafter; Linux users can run `./setup-star-map.sh` once and
then `./start-star-map.sh`. Manual development launch remains:

```bash
python -m pip install -r requirements-gui.txt
python launch.py
```

The main page is Studio 1.4. It starts with a Shanghai demonstration.
Choose 新建 for a blank project. Use 时间与地点 and 文字与星空 to define
the observation and text, then 设计 to choose Museum, Editorial, Celestial
or Archive and adjust the six inks, size and bleed. Studio projects are
downloaded .starmap files and should be reopened in Studio. Do not pass
a Studio project to the classic CLI to reproduce a Studio design.

### Classic GUI (/classic)

The launcher checks Python and GUI dependencies without installing them. A
new GUI project starts with empty date, local-time, and place fields. Search
and confirm a place before Generate; missing required values receive friendly
prompts and do not trigger geocoding or rendering. Generate writes SVG, PDF,
and PNG once into a page-local temporary workspace. Export downloads those
fresh artifacts directly; it never calls `StarMapEngine.export()` or rerenders.
Open and Save use dialogs, and page/session state (including location,
candidate list, project path, preview, dirty flag, zoom, and workspace) is
isolated per browser client. The canonical project config does not persist the
temporary output path.

The app binds to `127.0.0.1` by default and is intended for local use. A
non-loopback host requires the explicit `--allow-remote` flag on a trusted
network. `python app.py --native` remains an optional NiceGUI native window.

The GUI uses the public `time_place_star_map.engine.StarMapEngine` API. It
searches a place only after an explicit action, presents ambiguous candidates,
supports manual latitude/longitude plus IANA timezone confirmation, previews
the authoritative SVG, and exports PDF/SVG/PNG. The browser UI does not send
telemetry or store place names remotely; place-name searches may send the
entered string to Nominatim as described in `THIRD_PARTY_NOTICES.md`.

## Output contract

A normal completed run creates:

```text
output/
├── star-map.svg
├── star-map-print.pdf
├── star-map-preview.png
├── metadata.json
├── resolved-config.yaml
└── accuracy.txt
```

Do not claim the chart is a literal photograph. By default it represents computed astronomical positions above the geometric horizon and does not model weather, clouds, local terrain, light pollution, or human-eye limiting magnitude under the actual conditions.

## Hash policy

- The renderer may automatically record hashes of the JPL ephemeris, Hipparcos catalog, and Stellarium constellation data in `metadata.json` for provenance and reproducibility.
- A normal render does **not** require manually recalculating or verifying those source-data hashes.
- Verify source-data hashes only when the user requests an audit, when diagnosing changed or suspicious results, or when integrity/reproducibility is specifically at issue.
- Do not calculate or verify hashes for the generated SVG, PDF, PNG, `metadata.json`, or `accuracy.txt` by default. Output-file hashes are appropriate only when requested for archival, transfer-integrity, or tamper-evidence purposes.
- Hash verification is not a substitute for checking output existence, print dimensions, metadata correctness, and the rendered preview.

## References

- Astronomy and data provenance: `references/astronomy.md`
- Visual system and personalization rules: `references/design.md`
- Physical print requirements: `references/print.md`
- External data/licensing notes: `THIRD_PARTY_NOTICES.md`
