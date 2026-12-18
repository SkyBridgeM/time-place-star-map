# Studio design

Set `studio.edition` to one of these lowercase identifiers.

| Edition | Composition | Useful for |
| --- | --- | --- |
| `museum` | Cream paper, forest green disc, constellation engravings | A framed keepsake |
| `editorial` | Large headline, vermilion disc, asymmetrical caption | A city or travel print |
| `celestial` | Deep blue sky and a procedural Milky Way | A luminous night scene |
| `archive` | Teal field, coordinate grid and ecliptic | An observing record |

Choose `studio.palette` from the swatches below, listed in Studio order. `original` keeps each edition’s own colours. Museum and Editorial share the light variants of the other presets. Celestial and Archive use their dark variants.

| 1 | 2 | 3 | 4 | 5 | 6 |
| --- | --- | --- | --- | --- | --- |
| 原色 `original` | 松烟 `pine` | 青花 `blue` | 陶红 `clay` | 葡萄酒 `wine` | 黑白 `mono` |
| 琥珀 `amber` | 黛紫 `plum` | 霜蓝 `frost` | 苔绿 `moss` | 落日 `sunset` | 鎏金 `gold` |

For exact colours, `studio.inks` overrides the palette. Supply six quoted RGB hex values in order of paper, sky, stars, headline, secondary text or detail, and accent. The accent controls engravings, lines, glow or grid depending on the edition. Studio checks for a contrast ratio of at least 3:1 between stars and sky and between both text colours and paper. Museum also requires 3:1 between disc and paper and 2:1 between engravings and disc. Archive requires 2:1 between ecliptic and disc.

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
