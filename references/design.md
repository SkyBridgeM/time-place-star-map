# Studio design

Set `studio.edition` to one of these lowercase identifiers.

| Edition | Composition | Useful for |
| --- | --- | --- |
| `museum` | Cream paper, forest green disc, constellation engravings | A framed keepsake |
| `editorial` | Large headline, vermilion disc, asymmetrical caption | A city or travel print |
| `celestial` | Deep blue sky and a procedural Milky Way | A luminous night scene |
| `archive` | Teal field, coordinate grid and ecliptic | An observing record |

Choose `studio.palette` from `original`, `pine`, `blue`, `clay`, `wine`, or `mono`. The last two editions use dark variants. For exact colours, `studio.inks` overrides the palette. Supply six quoted RGB hex values in order of paper, sky, stars, headline, secondary text or detail, and accent. The accent controls engravings, lines, glow or grid depending on the edition. Keep stars distinct from the sky and text distinct from paper.

```yaml
studio:
  edition: museum
  language: both
  inks: ["#f6efdc", "#183a30", "#fff2ca", "#162e24", "#907243", "#ffe6ac"]
  options: {lines: true, labels: true, engravings: true, expanded: true, moon: true, sun: false}
```

Set `studio.language` to `zh`, `en`, `both` or `classic` (default). Classic retains original labels and Chinese notes. Other modes change generated captions and reading text, including PDF page two. Preserve all personal wording and supply a local font covering the chosen scripts. Set `studio.options.expanded` explicitly for the 13-motif Museum collection. If omitted, classic uses four and other languages use thirteen. Saved `studio.frame` settings only affect Studio preview.

Engravings apply to Museum, labels to Museum and Archive, and constellation lines to all but Celestial. Moon and Sun appear only above the horizon. The Milky Way and engravings are decorative.

Use `event.display_place` for the printed place and `display_metadata.title` for a separate headline. Without a title, Celestial uses “Under One Sky” and the other layouts use the place. Keep titles short (80 characters maximum). Use `display_metadata.custom_message` for an optional single line (160 characters maximum). Long lines shrink to fit. Inspect their readability before delivery.
