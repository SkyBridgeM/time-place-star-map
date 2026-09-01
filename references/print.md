# Print Reference

## Print-first output

Authoritative formats:
1. SVG master
2. vector PDF print file
3. PNG preview/alternate

Do not create a low-resolution raster and upscale it for print.

## Standard paper sizes

- A4: 210 × 297 mm
- A3: 297 × 420 mm
- A2: 420 × 594 mm
- A1: 594 × 841 mm

## Custom portrait trim sizes

Use the same `print` section for a custom finished size:

```yaml
print:
  paper_size: custom
  width_mm: 500
  height_mm: 700
  orientation: portrait
```

The dimensions are exact millimetres and are resolved before layout. Supported
custom portrait ratios are `0.60 <= width_mm / height_mm <= 0.80`; dimensions
outside the practical physical canvas or this ratio are rejected with a clear
error rather than force-fitting the composition.

Default only when the user has no preference: A2 portrait.

## Raster preview

Export preview PNG at the configured DPI.

Default: 300 DPI.

600 DPI may be requested, but SVG/PDF remain the real masters.

## Thin-line safety

Starting targets:
- constellation lines: ~0.10–0.15 mm
- outer border: ~0.25–0.35 mm

Inspect at 100% physical scale before delivery.

## Bleed

Do not assume a printer’s workflow.

Default `bleed_mm: 0`.

If professional full-bleed trimming is requested and no printer spec is supplied, a 3 mm bleed variant is a reasonable starting point. Set `print.bleed_mm: 3`; the renderer then enlarges the SVG/PDF document by 3 mm on every edge, extends the near-black background through the bleed, keeps the trim dimensions explicit in metadata, and leaves the circle/border safe area trim-relative. `print.crop_marks` is false by default and requires a positive bleed when enabled. The PDF `MediaBox` is the full document and its explicit `TrimBox` is the bleed inset corresponding to the finished trim; SVG and PNG dimensions describe the full document canvas.

Do not add crop marks unless requested.

## Color

The default artwork is RGB near-black and gray-white.

Do not automatically convert to CMYK. Fine-art/giclée workflows often prefer RGB.

If a print provider supplies an ICC profile or CMYK requirement, generate a provider-specific export separately.

## Fonts

For PDF, embed supported TrueType/OpenType fonts through Matplotlib where possible.

For SVG, the renderer converts text to paths by default for visual portability.

Never include/distribute the underlying font files.

## Final inspection

Before delivery verify:
- physical page dimensions
- border inset
- no clipped text
- no missing CJK glyphs
- vector content preserved
- faint lines survive
- PNG preview matches SVG/PDF composition

For this near-black, low-contrast design, an A4 physical proof is strongly
recommended before committing to an A2, A1, or custom final print. Emissive
screen black is not equivalent to paper/ink black; faint stars and
constellation lines can lose additional dark detail on press. Do not assume a
screen preview is a color-managed print proof, and do not compensate with an
aggressive contrast profile.
