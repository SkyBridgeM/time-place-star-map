# Hand this package to Codex

You can unzip this folder anywhere inside a project and give Codex this prompt:

> Read `time-place-star-map/SKILL.md` and treat that skill as authoritative for this task. Set up its Python dependencies in an isolated environment if needed. Then make a print-ready star map for the date, local time, and place I give you. Ask me only for missing required values, my intended print size, and whether I want custom text. Do not invent personal copy. Use real astronomical calculations, render SVG/PDF/PNG, inspect the PNG preview, and revise the layout if it looks like a classroom chart or software screenshot.

If you already know your event details, you can include them in the same prompt, for example:

> Use `time-place-star-map` for 2026-10-03, 22:00 local time, Mohe, China, A2 portrait. No custom message. Keep coordinates hidden. Render and inspect it before giving me the files.

For an exact custom trim, use for example:

> Use `time-place-star-map` for 2026-10-03, 22:00 local time, Mohe, China, custom 500 × 700 mm portrait, 3 mm bleed. No custom message. Keep coordinates hidden. Render and inspect it before giving me the files.

## What Codex should do

1. Read `SKILL.md` and the referenced astronomy/design/print notes.
2. Create a YAML request from `examples/example-config.yaml`.
3. Resolve reliable coordinates + IANA timezone if you did not provide them.
4. Create a venv and install `requirements.txt` if required.
5. Run `scripts/preflight.py`.
6. Run `scripts/render_star_map.py --config <request.yaml>`.
7. Open/inspect `star-map-preview.png`.
8. Compare the requested size to the A4 museum baseline; adjust only responsive presentation settings if the visual hierarchy needs improvement.
9. Return:
   - `star-map.svg`
   - `star-map-print.pdf`
   - `star-map-preview.png`
   - `metadata.json`
   - `resolved-config.yaml`
   - `accuracy.txt`

The first full render may download astronomy data into the local cache.
