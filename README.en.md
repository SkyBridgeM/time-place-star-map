<p align="center">
  <img src="docs/images/sky-header.jpg" width="100%" alt="Time &amp; Place Star Map · Shanghai · 2024-01-01 · 20:00 UTC+8">
</p>

<h1 align="center">Time &amp; Place Star Map</h1>

<p align="center">
  <strong>Choose a night you remember. Put its sky on your wall.</strong><br>
  Map the stars above a place at a moment in time. Pick a palette, add a dedication and export a print from the desktop app or your local browser.
</p>

<p align="center">
  <a href="https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <img alt="Python 3.12–3.14" src="https://img.shields.io/badge/Python-3.12%E2%80%933.14-19635a?labelColor=102c30">
  <a href="#print"><img alt="PDF · SVG · PNG" src="https://img.shields.io/badge/Export-PDF%20%C2%B7%20SVG%20%C2%B7%20PNG-19635a?labelColor=102c30"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-c09952?labelColor=102c30"></a>
</p>

<p align="center"><a href="README.md">简体中文</a> &nbsp; / &nbsp; English</p>

<p align="center">
  <a href="https://github.com/SkyBridgeM/time-place-star-map/archive/refs/heads/main.zip"><strong>↓ Download ZIP</strong></a> &nbsp; · &nbsp;
  <a href="#start">Quick start</a> &nbsp; · &nbsp;
  <a href="#skill">Agent Skill</a> &nbsp; · &nbsp;
  <a href="#studio">Make a map</a> &nbsp; · &nbsp;
  <a href="#print">Print guide</a> &nbsp; · &nbsp;
  <a href="CHANGELOG.md">Changelog</a>
</p>

---

## Download StarMap Studio for Apple Silicon

Open [v1.9.0 on GitHub Releases](https://github.com/SkyBridgeM/time-place-star-map/releases/tag/v1.9.0) and download **StarMap Studio_1.9.0_aarch64.dmg** from Assets. Open the disk image and drag **StarMap Studio.app** to Applications. Python is included. The first render downloads and verifies the astronomy data.

> [!WARNING]
> **Unsigned open-source build.** This app has no Apple Developer ID signature or notarization. Check the download source and compare the DMG’s SHA-256 with the release notes. If macOS blocks launch and you trust the verified copy, run the following in Terminal to clear quarantine and other extended attributes on this app, then reopen it.

```sh
xattr -cr "/Applications/StarMap Studio.app"
```

**Windows** users can still use the [setup and launch scripts](#start) or the [Python CLI](#skill). A Windows installer is planned for a later release.

### Local macOS 2.0.0 build

On this branch, the Apple Silicon desktop app links the Rust engine directly and supports eight editions. For an empty cache, run `cargo run --release --locked` in `desktop/` and download the astronomy data and Chinese fonts from the app. From the repository root, run `scripts/build_macos_v2.sh` with Xcode command line tools, Rust stable, Clippy, rustfmt and Tauri CLI 2. The build and app have no Python dependency. See the [desktop verification report](docs/V20_M2_DESKTOP_REPORT.md) for the separate QA harness.

## One sky, four editions

![Four sample prints of the same sky over Shanghai](docs/images/shanghai-designs.png)

<p align="center"><sub>SHANGHAI &nbsp; ✦ &nbsp; 31.23° N &nbsp; 121.47° E &nbsp; ✦ &nbsp; 2024.01.01 &nbsp; 20:00 UTC+8</sub></p>

From left to right, **Museum** pairs the sky with constellation engravings. **Editorial** sets the city in large type above a vermilion disc. **Celestial** traces the Milky Way across deep blue. **Archive** frames the stars with fine instrument markings.

<a id="start"></a>

## 01 &nbsp; Launch the web studio

On minimal Debian/Ubuntu systems, install the Skia runtime libraries and fonts with `sudo apt-get install libegl1 libgl1 libfontconfig1 fonts-dejavu-core fonts-noto-cjk`.

Install Python 3.12–3.14, unzip the source and open the project folder. Stay online during setup and the first render to download dependencies and astronomy data.

| System | Set up once | Start the studio |
| --- | --- | --- |
| macOS | Double-click `Setup Star Map.command` | Double-click `Start Star Map.command` |
| Windows | Double-click `Setup Star Map.bat` | Double-click `Start Star Map.bat` |
| Linux | `bash setup-star-map.sh` | `bash start-star-map.sh` |

Keep the terminal open while you work. If your browser does not open automatically, visit the local address printed in the terminal. If macOS reports a permission error, run `chmod +x "Setup Star Map.command" "Start Star Map.command"` in the project folder.

**Automatic mirror selection** works without configuration. Each missing or invalid dataset triggers a separate speed check unless a ranking from the past 24 hours is available. China-VO uses HTTP. Similar speeds favor HTTPS. All three files must match pinned SHA-256 values. Set `TPSM_MIRROR=cn` to bypass probing and use a fixed order. See [data mirrors](references/astronomy.md#data-mirrors).

<a id="studio"></a>

## 02 &nbsp; Make your first map

The interface is in Chinese. The studio opens with an editable Shanghai example. Try a different layout or palette under **设计** (Design) to see how the same sky looks in each style.

![Four Studio layouts for the same Shanghai observation](docs/images/studio-1.5.png)

1. Choose **新建** (New). Under **时间与地点** (Time and place), enter the local date and time at the observing site. Click any date or time field to open its picker, type a value, or scroll over the focused field to adjust it.
2. Search for a place. Studio searches the bundled offline common-cities gazetteer first without network access, disambiguates homonymous cities, and fills coordinates and IANA time zones. If no local match is found, enter coordinates manually or explicitly click online OpenStreetMap lookup. If the clocks went back that day and the time occurs twice, choose the correct UTC offset.
3. Click **生成星图** (Generate). Under **文字与星空** (Text and sky), edits to the title, message and printed place update automatically. Generate again after changing the time, location or sky details.
4. Under **设计** (Design), choose a finished size and palette. Click **四版对比** below the preview and select a thumbnail to continue editing. Each layout keeps its own inks and shares the copy and print settings. Click **保存项目** (Save project) to save a `.starmap` file. Use **打开** (Open) to resume later. Generating a preview does not save the project.

**12 palettes** are available in each of the four layouts. The six new choices are Amber, Plum, Frost, Moss, Sunset and Gold. See the [swatches and configuration names](references/design.md).

**Dedications** can contain up to 160 characters across three lines. Press Enter to set line breaks or let Studio balance the lines automatically. Saved projects and PNG, PDF and SVG exports preserve manual breaks. If the title, printed location or message falls below 8 pt at trim size, shorten it or increase the paper size. Daytime maps show stars above the horizon, usually invisible to the naked eye in daylight.

### Framing and language

Choose 装框 below the artwork to preview black, white, walnut or natural wood on a light or dark wall. The simulated rail is 18 mm wide. The mat adds 0–100 mm per side. Common sizes share a wall scale, with larger frames reduced to fit. 印刷稿 returns to trim view. Projects remember these controls. All exports exclude the frame, mat and wall.

![Bilingual Sydney print in walnut](docs/images/studio-1.7.png)

Under 文字与星空 choose classic, Chinese, English or bilingual labels and notes. Personal text stays in its original language. Constellations use international Latin names in English. New Museum projects use 13 motifs, including nine new engravings. Older files retain the four original motifs until you enable 扩充版画. Plates are decorative. They follow at least three visible stars in a constellation and may shrink, move slightly inward or be omitted near boundaries and other plates.

**Chinese typography** uses bold Song for Museum, heavy Song with sans-serif captions for Editorial, Kai with light Song for Celestial and a sans-serif hierarchy for Archive. Latin runs retain the edition’s typeface. Local fallbacks include Songti, Kaiti, PingFang, Microsoft YaHei, Source Han and Noto CJK. Install a suitable font and restart if a glyph is missing. Studio bundles seven Latin fonts, offers four presets and can download seven verified Chinese fonts. Layouts refresh when the font set changes. Saved projects do not embed fonts and may reflow on another computer. Keep exported files to preserve outlines and check the font license for your intended use.

**Caching and compatibility**. The desktop app holds eight scenes for the current observation. The legacy browser version holds four scenes. Its server keeps up to eight projections keyed by UTC instant, coordinates, time zone, fold and data file metadata. Layouts still need to draw their own backgrounds. Reopen the project after replacing local data. Restarting the service clears memory caches. The project schema remains 1.4 and supports 1.4.0–1.9.0 files.

### Sky notes

Open **解读** for the local Sun, Moon, up to three named bright stars, and Mercury through Saturn when above the horizon. The legend follows the edition and display switches. Positions describe geometry, not naked-eye visibility. North is up and east is left.

![Studio sky notes](docs/images/studio-1.6.png)

PDF defaults to one page. Select **PDF 附第二页解读与图例** or set `print.reading_page: true` for a second page with matching trim and bleed. Notes follow the print language and use a light background. Install a local CJK font for Chinese text. PNG and SVG remain artwork only.

[Skyfield](https://rhodesmill.org/skyfield/almanac.html#phases-of-the-moon) supplies the geocentric lunar longitude difference. Principal phase labels span ±6° around each multiple of 90°. The enlarged disk uses local illumination and the projected direction toward the Sun. Eclipses and earthshine are omitted. Both solar and lunar markers require centre altitude ≥ 0°. Day starts at 0°. Civil, nautical and astronomical twilight extend down to −6°, −12° and −18° respectively, following [USNO twilight angles](https://aa.usno.navy.mil/faq/RST_defs). Night starts below −18°. High-latitude extrema over the local date distinguish polar day and polar night. Refraction and solar radius are excluded.

<a id="print"></a>

## 03 &nbsp; From screen to frame

**Start with the frame.** Under 设计 (Design), choose A4 through A1, a photo size such as 30 × 40 cm, or enter the dimensions of your own frame opening.

| Use | Format | What to check |
| --- | --- | --- |
| Printing | PDF | Confirm the finished size. Check **四周预留裁切边 3 mm** if your printer requires 3 mm bleed on all sides |
| Further design work | SVG | Type is outlined. Engravings and the Milky Way texture are raster elements. Optional 3 mm bleed |
| Sharing | PNG | Trimmed image, 4000 pixels on the long edge |

The studio exports in RGB. An A2 print measures 420 × 594 mm after trimming. With 3 mm bleed on each side, the document measures 426 × 600 mm. The preview always shows the trimmed composition.

<a id="skill"></a>

## 04 &nbsp; Agent Skill

**Generate a finished print without running a browser or web server.** Place the complete `time-place-star-map` folder in your agent’s skills directory or ask it to read [SKILL.md](SKILL.md) in your workspace. The host needs local Python execution and file delivery.

> Make an A3 print PDF of the sky over Shanghai at 8 pm on 1 January 2024. Use a deep blue Milky Way design.

Activate a Python 3.12–3.14 virtual environment in the repository root. Install the dependencies once and try the [sample configuration](examples/example-config.yaml).

```sh
python -m pip install -r requirements.txt
python scripts/generate.py --config examples/example-config.yaml --output output/Shanghai
```

The command writes only `output/Shanghai.png`. Add `--format pdf` for print or `--format both` for both files. You can also pass a saved Studio `.starmap` project to `--config`. Use a fresh output name for each run. The first render downloads astronomy data. If upgrading Studio, rerun the setup script to update dependencies.

[Layouts and inks](references/design.md) · [Location and time](references/astronomy.md) · [Print sizes](references/print.md)

---

## Under the hood

[Run Studio regressions and CI checks locally](docs/studio-qa.md)

<details>
<summary><strong>How are star positions calculated? What goes online?</strong></summary>

Studio and file exports check SHA-256 for DE440s, Hipparcos and Stellarium before use. Failed or invalid downloads trigger fallback. Only verified files replace cached data. For offline rendering within the DE440s range, supply coordinates and a time zone after caching all three files.

The renderer uses Skyfield, JPL ephemerides and the Hipparcos catalogue to calculate star positions. Daytime maps still show stars above the geometric horizon. The calculation excludes the effects of daylight, weather, terrain and light pollution on visibility. Constellation engravings and the Milky Way texture are decorative.

Astronomy data is cached locally. Place searches stay local unless you explicitly choose online lookup in Studio, pass `--online` for a plain CLI configuration without coordinates, or use Python search `mode="online"` or export `online=True`. These options send the query to Nominatim. Legacy `auto` now stays local. Saved projects require confirmed coordinates. Desktop 2.0 uses in-process IPC. The legacy browser server listens on `127.0.0.1` by default. Keep it off the public internet.

</details>

The code is available under the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for data and artwork sources and terms.

<p align="center"><a href="#start">↑ &nbsp; Back to quick start</a></p>
