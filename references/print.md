# Print settings

Use `print.paper_size` with `A4`, `A3`, `A2` (default) or `A1`. For a frame specify the finished size in millimetres.

```yaml
print:
  paper_size: custom
  width_mm: 300
  height_mm: 400
  bleed_mm: 3
```

Use portrait sizes with width 180–800 mm, height up to 1200 mm and width divided by height between 0.60 and 0.80 inclusive. The composition fits without stretching.

- PNG is RGB artwork with a 4000 px long edge at trim size. It excludes bleed.
- PDF is a single print page with vector paths and stars. Engravings and the Milky Way use raster layers. Text is outlined. Print at actual size.
- Default `bleed_mm` is 0. Use 3 only for requested edge trimming. An A2 page then measures 426 × 600 mm with a 420 × 594 mm TrimBox. Confirm the printer accepts RGB.
- For a manually editable SVG, use Studio's export menu. The skill delivers PNG or PDF.
