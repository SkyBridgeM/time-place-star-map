# Time & Place Star Map · 时地星图

[![CI](https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml/badge.svg)](https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml) · [MIT](LICENSE) · [下载 / Releases](https://github.com/SkyBridgeM/time-place-star-map/releases)

选择一个时间和地点，重建当时地平线以上的星空，制作一幅可以装框的纪念画。

Create a print-ready star map for a moment and place. The local studio uses Skyfield, JPL ephemerides and the Hipparcos catalogue to compute star positions.

![Studio 1.4](docs/images/studio-1.4.png)

## 快速开始

下载并解压源码，准备 Python 3.12–3.14。首次安装和首次生成星图需要联网下载依赖与天文数据。

| 系统 | 首次安装 | 日常启动 |
| --- | --- | --- |
| macOS | 双击 `Setup Star Map.command` | 双击 `Start Star Map.command` |
| Windows | 运行 `Setup Star Map.bat` | 运行 `Start Star Map.bat` |
| Linux | `bash setup-star-map.sh` | `bash start-star-map.sh` |

首页展示可编辑的上海示例。点击「新建」，输入当地时间和地点，确认坐标后生成星图。在「设计」中切换版式、配色和尺寸。保存项目可下载 `.starmap` 文件。印刷建议导出 PDF，需要满版裁切时可勾选 3 mm 出血。

手动输入坐标可跳过地名查询。请仅在本机运行。星座版画和银河纹理为装饰，星位由天文数据计算。第三方数据的署名和许可见 [资源说明](THIRD_PARTY_NOTICES.md)。

## Studio 1.4

The local start command opens the Chinese print studio at `/`. The first
view is an editable Shanghai example. Choose 新建 for a blank project.
Use 时间与地点 to enter local time, select search results or enter coordinates.
Use 文字与星空 to edit the printed label, heading, one-line message and sky
details. Generate again after changing these fields. In 设计, choose Museum,
Editorial, Celestial or Archive. Each keeps its own six inks. Size and palette
changes update the preview locally.

PDF and SVG include optional 3 mm bleed. PNG is a trimmed preview with a
2400 px long edge. Vector stars and outlined type share a composition with
raster engravings or a decorative Milky Way texture. The latter follows the
galactic plane and is not a photographic record. Daytime charts include
stars geometrically above the horizon regardless of daylight.

保存项目 downloads a .starmap file. 打开 restores the project from disk.
Use the studio to reopen 1.4 artwork. Classic project imports transfer
observation and text to a new layout. For the original layout, crop marks,
configurable PNG resolution, or classic project editing, choose 经典版
(`/classic`). The CLI continues to use the classic renderer.

## Classic renderer

Every classic request selects one visual preset: `framed` (the default), `minimal`, or
`archive`. The selected preset is written to `resolved-config.yaml` and project
files. `archive` preserves the original `assets/museum-style.yaml` appearance;
legacy requests that still use `poster` default to it for compatibility.
When the GUI opens an older `.starmap` file without `style_preset`, it assigns
`archive` before showing the project. A new CLI/API config with no legacy
`poster` section defaults to `framed`.

## GUI Quick Start

For a new studio project:

```text
Setup once → Start Star Map → 新建 → 时间与地点 → 生成星图 → 设计 → 导出 PDF
```

### Windows

First time, double-click `Setup Star Map.bat`. Later, double-click `Start Star
Map.bat`.

### macOS

First time, double-click `Setup Star Map.command`. Later, double-click `Start
Star Map.command`. If macOS does not preserve executable permissions after
copying the repository, run:

```bash
chmod +x "Setup Star Map.command" "Start Star Map.command"
```

### Linux

Run `./setup-star-map.sh` once, then `./start-star-map.sh` whenever you want to
open the GUI. The scripts use paths relative to the repository and keep the
virtual environment local to it.

The stable browser mode opens the local address shown in the terminal;
`python app.py --native` remains an optional NiceGUI native window when
available. A new project starts with empty date, time, and place fields. Search
and confirm a place, then Generate preview before exporting.

Print labels follow the confirmed place until you enter a custom label. Clear
that field to return to automatic naming. Use Time precision for approximate
times. When clocks move back, choose the occurrence by its UTC offset.
Generating a preview does not save your project. New and Open ask before
discarding unsaved edits. Browsers may also warn on reload or tab close.

### Classic controls

The classic GUI keeps only essential inputs on the home page: date, time, place, print
size, optional custom message, and Generate/Export. Advanced visibility and
print switches are folded away. Open and Save use dialogs, so project paths do
not permanently occupy the main page. Preview exports download the files from
the latest fresh render; editing any field makes Export unavailable until a
new Generate.
After any edit, the previous preview is marked stale and Export stays disabled
until Generate preview runs again; Save always records the current form values.

Place-name resolution is explicit rather than per-keystroke. A search can
return several candidates (for example, multiple places named Cambridge),
which must be confirmed. The location dialog provides a dependency-free manual
calibration path for latitude, longitude, and IANA timezone; this remains
reliable when an interactive map provider is unavailable.

![Example star map](docs/images/star-map-example.png)

![Local GUI](docs/images/gui-screenshot.png)

## What is included

- `SKILL.md` — Codex instructions
- `scripts/render_star_map.py` — astronomy + layout + SVG/PDF/PNG exporter
- `scripts/preflight.py` — environment check
- `scripts/validate_skill.py` — package/frontmatter check
- `assets/museum-style.yaml` — original archive visual system
- `assets/style-presets.yaml` — approved framed/minimal visual overrides
- `examples/example-config.yaml` — request schema/example
- `references/` — astronomy, design, and print requirements
- `agents/openai.yaml` — optional Codex skill UI metadata
- `requirements.lock` — full CPython 3.14 environment lock used for repeatable renders/tests (including pinned `pypdf` for PDF boxes)
- `requirements-dev.txt` — runtime pins plus pytest for the offline core test suite
- `tests/test_core.py` — projection, time, typography, layout, config, collision and sanity tests
- `time_place_star_map/` — GUI-independent Engine API, models, errors, and NiceGUI page
- `app.py` — browser-first local GUI launcher
- `launch.py` — dependency/version check and friendly GUI launcher
- `requirements-gui.txt` — optional NiceGUI dependency layer
- `Setup Star Map.bat` / `Start Star Map.bat` — Windows one-click setup/start
- `Setup Star Map.command` / `Start Star Map.command` — macOS one-click setup/start
- `setup-star-map.sh` / `start-star-map.sh` — Linux setup/start scripts

Large external astronomy datasets are deliberately not bundled. They are downloaded into a cache on first real render.

See `RUN_WITH_CODEX.md` for a copy-paste handoff prompt.

## Fastest way to hand this to Codex

Unzip the folder and tell Codex something like:

> Read `time-place-star-map/SKILL.md`. Install its requirements in an isolated environment if needed. Then use the skill to make a star map for my specified date, local time and place. Ask me only for missing required values and whether I want custom text. Render and inspect the preview before giving me the print PDF/SVG.

Codex should follow the skill and do the setup itself.

## Manual setup

For development or a manual environment, the following remains supported:

```bash
cd time-place-star-map
bash scripts/bootstrap.sh
# or manually create a venv and install requirements.txt
python scripts/preflight.py --config examples/example-config.yaml
python scripts/render_star_map.py --config examples/example-config.yaml
# optional core checks
python -m pip install -r requirements-dev.txt
python -m pytest -q tests
```

The direct developer entry point is `python app.py`. The launcher does not
install packages automatically; if dependencies are missing it prints a short
message directing you to the Setup script or `requirements-gui.txt`.

## What it is

This is a deterministic astronomy and print pipeline: Skyfield/JPL and the
Hipparcos catalog supply positions, Stellarium constellation line data supplies
stick figures, and the museum visual system turns them into a vector SVG and
PDF. It is print-first, supports A4/A3/A2/A1 and validated custom portrait
sizes, and does not use AI-generated astronomical positions, astrology,
telemetry, or automatically written personal copy.

## Print & Export

PDF is the default print deliverable, SVG is the authoritative editable/archive
master, and PNG is a preview/digital copy. `print.bleed_mm` extends the document
canvas while keeping the trim explicit; the PDF records MediaBox and TrimBox.
The GUI shows finished dimensions in plain language rather than exposing
renderer internals.

## Location Accuracy

If a place name is provided, the GUI/Engine may send it to the configured
Nominatim service. Results are cached for the current session and are never
looked up on every keypress. You can avoid network geocoding completely by
providing latitude, longitude, and an IANA timezone; DST folds and nonexistent
local civil times are rejected or require explicit selection.

## Astronomy Accuracy

The map is an astronomically computed geometry map above the geometric horizon,
not a photograph or a naked-eye visibility simulation. It does not model
weather, terrain, clouds, light pollution, or the appearance of a particular
print process. First-run JPL, Hipparcos, and constellation data may be cached
from their upstream sources.

## CLI / Codex Skill

Existing CLI usage remains supported:

```bash
python scripts/preflight.py --config examples/example-config.yaml
python scripts/render_star_map.py --config examples/example-config.yaml
```

For repeatable integrations, use the thin API:

```python
from time_place_star_map.engine import StarMapEngine

engine = StarMapEngine()
locations = engine.search_locations("Cambridge")
resolved = engine.resolve_location(locations[0])
config = engine.apply_location(engine.new_project(), resolved)
preview = engine.generate_preview(config)
exports = engine.export(config, formats=["pdf", "svg", "png"])
```

`.starmap` files are a human-readable YAML wrapper around the same config and
can be saved/loaded by `StarMapEngine.save_project` and `load_project`.

## Installation

Core/CLI reproducibility is pinned by `requirements.txt` and
`requirements.lock`. Install `requirements-gui.txt` only when using the local
GUI; it layers NiceGUI on top of the core requirements. `requirements-dev.txt`
adds pytest for offline tests. Python 3.12+ is recommended (the checked
environment is CPython 3.14).

## Data & First-run Downloads

Large astronomy datasets are deliberately not bundled. A first real render may
download DE440s/DE440, Hipparcos, and pinned Stellarium constellation data into
the platform cache. Keep the cache outside the repository. A configured local
JPL BSP can be supplied for supported historical/future ranges.

## Privacy / Network Use

There is no account, cloud sync, telemetry, analytics, or location database.
Only explicit place searches may send the entered place string to Nominatim;
direct coordinates and timezone skip that request. Astronomy data downloads go
to the local cache and use their upstream public URLs.

This application is designed for local use and should not be exposed directly
to the public Internet. It binds to `127.0.0.1` by default. A non-loopback
host such as `0.0.0.0` is refused unless `--allow-remote` is supplied
explicitly on a trusted network.

## Testing

```bash
python scripts/validate_skill.py .
python -m pytest -q tests
python -m compileall -q time_place_star_map app.py launch.py scripts
```

CI runs validation, offline/core tests, and import/application-construction
smoke checks without forcing astronomy data downloads.

## Project Structure

The studio combines `time_place_star_map/artwork.py`, `studio_api.py` and
the browser files in `time_place_star_map/studio/`. The classic UI and CLI
use `scripts/render_star_map.py`. Generated artwork, caches, environments and
personal projects are excluded from the release.

## Third-party Data

See `THIRD_PARTY_NOTICES.md` for JPL, Hipparcos, Stellarium, OpenStreetMap
Nominatim, fonts, and Python dependency notices. No third-party font files are
bundled.

## License

The project code is available under the [MIT License](LICENSE).
Third-party data, dependencies and fonts retain their own terms.
See [third-party notices](THIRD_PARTY_NOTICES.md) before redistributing data or artwork.
