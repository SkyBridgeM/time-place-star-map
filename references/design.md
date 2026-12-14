# Museum Design Reference

## Visual presets

Requests choose one visual preset with top-level `style_preset`:

- `framed` is the default: a restrained inset frame, sparse labels, and the
  approved A2 typography baseline.
- `minimal` removes the frame and labels while retaining the Moon when it is
  above the horizon.
- `archive` is the original `assets/museum-style.yaml` visual system and is
  used automatically for legacy `poster` requests without an explicit preset.

The selected preset supplies visual defaults first. Explicit `visual` fields
then override those defaults. Event, astronomy, display, and print settings
remain independent of the visual choice.

## Target feeling

The poster should feel like:

**astronomy × graphic art × private memory**

not:

- a classroom chart
- planetarium software UI
- an astrology chart
- a blue/purple “space wallpaper”
- a wedding invitation with stars added

The intended romance is quiet and archival: objective sky above, personal meaning below.

## Progressive discovery

At ~3 m:
- the circular sky and overall black field dominate

At ~1 m:
- constellation structure and main typographic hierarchy become apparent

At ~30 cm:
- subtle constellation names, selected bright-star names, planet labels, and optional coordinates may be discovered

If dense text dominates at room distance, simplify.

## Composition

Default portrait composition:
- thin inset border
- large but uncramped circular sky in the upper half
- generous gap below the circle
- optional user message
- title
- restrained place/date/time metadata

The circle should usually occupy roughly 72–76% of page width.

Do not push the circle close to the outer border.

The A4 composition is a visual baseline, not a coordinate or pixel master.
For every resolved portrait trim size, derive the circle, lower stack, and
safe area from the actual trim width/height. A gentle ratio adjustment keeps
400 × 600 mm and 500 × 700 mm balanced without turning larger paper into a
denser teaching chart.

If no custom message is present, remove the message area and rebalance the lower typography vertically.

## Star hierarchy

Star brightness must visibly affect symbol size.

Desired result:
- a few strong anchors
- a middle field of readable stars
- many faint stars that nearly disappear from ordinary viewing distance

Avoid a uniform “salt sprinkled on black paper” texture.

## Lines/labels

Constellation lines:
- very thin
- lower contrast than stars
- discoverable only at closer viewing distances

Default labels:
- sparse constellation labels
- sparse bright-star labels
- subtle visible planets

Default hidden:
- legend
- coordinate grid
- constellation boundaries
- N/E/S/W
- star catalog identifiers
- Bayer/Flamsteed designations
- large planet symbols
- moon-phase infographic

Omit a label rather than force an overlap.

## Typography

Use neutral modern sans-serif typography with a museum/scientific-archive character.

Avoid:
- handwriting fonts
- decorative scripts
- sci-fi UI fonts
- glowing text
- faux-gold romantic typography

Do not redistribute font files.

The renderer selects from installed fonts and checks each font's OpenType/TrueType `cmap` for every character before rendering. Chinese, Japanese kana, and Korean Hangul therefore need a real installed covering font; no font is downloaded or bundled. SVG text is converted to paths for robust print output.

Sizes are physical points at A2, scaled by the fourth root of resolved trim
area and clamped independently for title, metadata, message, and labels. The
`archive` values remain the original museum baseline. The default `framed`
title is 21 pt at A2, with 18–28 pt responsive caps for A4 through A1; it uses
normal weight and a soft light-gray title color so the sky remains the primary
anchor. `minimal` keeps its own larger title treatment. Stars, object markers,
and constellation lines may receive only a capped low-exponent detail
adjustment on larger sheets; alpha hierarchy and astronomical data do not
change.

Vertical text is a measured stack. A missing custom message produces no message block. A provided message wraps only for layout (the characters are not rewritten) and fails clearly if the measured block cannot fit the safe area.

Labels share rendered bounding-box collision management. Anchors for stars, planets, Moon, and Sun are fixed; the renderer tries offsets and omits lower-priority labels when needed.

For user-supplied Chinese text, prefer an installed CJK sans font such as PingFang SC, Source Han Sans, Noto Sans CJK, or Microsoft YaHei.

## User text is opt-in

Never create a dedication automatically.

Valid states:
- `none`
- `provided`
- `assistant_draft_requested`

Only `provided` text goes directly into artwork.

If the user asks for help drafting, present text for approval before rendering it.

## Metadata is user-controlled

Calculation data does not imply display data.

Default visible metadata:
- display place
- date
- time

Default hidden:
- coordinates
- timezone

The title may be changed or removed.
