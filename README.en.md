<p align="center">
  <img src="docs/images/sky-header.jpg" width="100%" alt="Time &amp; Place Star Map · Shanghai · 2024-01-01 · 20:00 UTC+8">
</p>

<h1 align="center">Time &amp; Place Star Map</h1>

<p align="center">
  <strong>Choose a night you remember. Put its sky on your wall.</strong><br>
  Map the stars above any place at any moment in a native pure-Rust desktop app. Switch across eight editions and twelve palettes, add a dedication, and export print-ready artwork.
</p>

<p align="center">
  <a href="https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <img alt="Rust · Tauri 2" src="https://img.shields.io/badge/Desktop-Rust%20%C2%B7%20Tauri%202-19635a?labelColor=102c30">
  <a href="#print"><img alt="PDF · SVG · PNG" src="https://img.shields.io/badge/Export-PDF%20%C2%B7%20SVG%20%C2%B7%20PNG-19635a?labelColor=102c30"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-c09952?labelColor=102c30"></a>
</p>

<p align="center"><a href="README.md">简体中文</a> &nbsp; / &nbsp; English</p>

<p align="center">
  <a href="https://github.com/SkyBridgeM/time-place-star-map/releases/tag/v2.0.0"><strong>↓ Download macOS 2.0.0</strong></a> &nbsp; · &nbsp;
  <a href="#editions">8 Editions</a> &nbsp; · &nbsp;
  <a href="#studio">Make a map</a> &nbsp; · &nbsp;
  <a href="#print">Print guide</a> &nbsp; · &nbsp;
  <a href="#skill">CLI &amp; Skill</a> &nbsp; · &nbsp;
  <a href="CHANGELOG.md">Changelog</a>
</p>

---

## Download StarMap Studio for Apple Silicon (v2.0.0)

Open [v2.0.0 on GitHub Releases](https://github.com/SkyBridgeM/time-place-star-map/releases/tag/v2.0.0) and download **StarMap Studio_2.0.0_aarch64.dmg** (**16.08 MiB**). Open the disk image and drag **StarMap Studio.app** to Applications.

- **Pure-Rust single-process engine**: v2.0.0 completely removes the bundled Python runtime, PyInstaller sidecar, and local loopback HTTP server. The DMG drops from 62.2 MiB to **16.08 MiB** with a single Mach-O binary, faster startup, and half the idle memory footprint.
- **8 editions × 12 palettes**: Adds four pure-vector editions—**Folio**, **Oriental**, **Horizon**, and **Meridian**—alongside the original four.
- **Bilingual English / Chinese UI**: Auto-detects your system language on first launch and switches instantly between English and Chinese via the header `EN / 中文` toggle, including the window title and native macOS menus.
- **Project compatibility**: Preserves `schema_version: "1.4"` and opens all saved `.starmap` projects from v1.4 through v1.9.

> [!WARNING]
> **Unsigned open-source build.** This app has no Apple Developer ID signature or notarization. Verify the download source and compare the DMG’s SHA-256 with the release notes. If macOS blocks launch and you trust the verified copy, run the following in Terminal to clear quarantine and other extended attributes on this app, then reopen it.

```sh
xattr -cr "/Applications/StarMap Studio.app"
```

**Windows** installers are planned for a later release (v2.0.0 already migrates the core engine and embedded IANA time zone database to cross-platform Rust). In the meantime, Windows and Linux users can run the [legacy browser studio](#start) or [CLI / Agent Skill](#skill).

### Build v2.0.0 locally on macOS

Install Xcode command line tools, Rust stable (`rustfmt` and `clippy`), and Tauri CLI 2 (if `cargo-tauri` is not installed, the script invokes `@tauri-apps/cli@2.13.1` via `npx`). Rust tests expect verified local astronomy and CJK font caches; on an empty cache, run `cd desktop && cargo run --release --locked` first to download them from the app.

```sh
./scripts/build_macos_v2.sh
```

The script checks both Cargo workspaces, builds the single-binary `.app`, ad-hoc signs it, and creates a verified `.dmg` in `desktop/target/release/bundle/{macos,dmg}` with zero Python dependency. See the [v2.0.0 desktop verification report](docs/V20_M2_DESKTOP_REPORT.md) and [M1 core report](docs/V20_M1_REPORT.md).

<a id="editions"></a>

## One sky, eight editions

### Original four: Museum · Editorial · Celestial · Archive

![Four classic prints of the same sky over Shanghai](docs/images/shanghai-designs.png)

<p align="center"><sub>SHANGHAI &nbsp; ✦ &nbsp; 31.23° N &nbsp; 121.47° E &nbsp; ✦ &nbsp; 2024.01.01 &nbsp; 20:00 UTC+8</sub></p>

From left to right, **Museum** pairs the sky with classical constellation engravings, **Editorial** sets the city in bold type above a vermilion disc, **Celestial** renders a 5050² Milky Way across deep blue, and **Archive** frames the stars with instrument graticules and the ecliptic.

### New in 2.0: Folio · Oriental · Horizon · Meridian

![Four new pure-vector editions and palette samples in v2.0](docs/images/v2-new-editions.jpg)

<p align="center"><sub>SYDNEY &nbsp; ✦ &nbsp; 33.86° S &nbsp; 151.21° E &nbsp; ✦ &nbsp; 2024.07.18 &nbsp; 21:00 UTC+10</sub></p>

- **Folio**: Our first ink-on-paper edition—triple letterpress ink rings, cinnabar/cobalt ecliptic accent, dashed celestial equator, copperplate dark stars on cotton paper, and an asymmetric two-column colophon with a lunar-phase stamp.
- **Oriental**: Asymmetric sky disc paired with vertical Chinese calligraphy title, cinnabar seal stamp, and vertical date inscription; automatically falls back to a clean horizontal bookplate layout for English or long titles.
- **Horizon**: Split-field night sky and warm paper band where the circular starfield crosses directly over the horizon with a crisp cutout rim.
- **Meridian**: Asymmetric Swiss constructivist poster with an upper-right sky disc pierced full-height by a vermilion/gold meridian axis, cropped orbital arcs, and a two-column observation log.

<a id="studio"></a>

## 01 &nbsp; Using StarMap Studio

Studio opens with an editable sample star map. Click **`EN / 中文`** in the top-right bar anytime to toggle the UI and native macOS menus between English and Chinese without losing your work.

![StarMap Studio 2.0.0 desktop interface with eight editions](docs/images/studio-2.0.png)

1. Click **New** and open **Time & Place** to enter the local date and time at the observing site. Click any segment to open its picker, type directly, or scroll over a focused field.
2. Search for a place. Studio searches the bundled offline city gazetteer first with zero network access, disambiguates homonymous cities, and fills coordinates and IANA time zones. If no local match is found, enter coordinates manually or explicitly click **Search OpenStreetMap online**. When clocks fall back for DST, pick the exact UTC offset.
3. Click **Generate Star Map**. Under **Text & Sky**, edits to the printed place, title, and dedication preview live. Click **Generate Star Map** again after changing time, location, or sky toggles.
4. Under **Design**, choose a paper size, framing preview, and any of the **12 palettes** (Original, Pine, Cobalt, Terracotta, Wine, Mono, Amber, Plum, Frost, Moss, Sunset, Gold — 96 built-in combinations across 8 editions) or fine-tune individual hex inks. Click **Compare 8** below the canvas to preview all eight editions side by side. Click **Save** to save a `.starmap` file and **Open** (or double-click in Finder) to resume later.

**Dedications** support up to 160 characters across three lines. Press Enter for manual line breaks or let Studio auto-balance lines cleanly. Manual breaks survive saving and PNG, PDF, and SVG export. Studio warns automatically if any print lettering drops below 8 pt at trim size.

### Framing, print languages & fonts

Click **Frame** below the artwork to preview walnut, oak, black, or white frames on a light or dark wall with a 0–100 mm mat (18 mm simulated rail). Framing is preview-only; all exports remain pure print artwork.

![Bilingual Sydney print in walnut](docs/images/studio-1.7.png)

Under **Text & Sky**, choose the **print language** (Classic, Chinese, English, or Bilingual) independently of the UI language, and switch between four curated typography presets. Studio bundles seven open-source Latin fonts and includes a concurrent SHA-256-verified downloader for seven open-source Chinese fonts that hot-refreshes layouts on completion. All exported text is converted to vector outlines so print shops never substitute fonts.

### Sky notes (optional PDF page 2)

Open **Notes** for the local Sun, Moon, Mercury through Saturn when above the horizon, up to three named bright stars, and an edition-specific symbol legend. North is up and east is left.

![Studio sky notes](docs/images/studio-1.6.png)

PDF defaults to one page. Check **Include page 2 sky notes & legend in PDF** (or set `print.reading_page: true`) to append a matching print page with explicit `MediaBox`, `BleedBox`, `TrimBox`, and `/PrintScaling /None`.

- Lunar phase uses the geocentric ecliptic longitude difference between Moon and Sun (±6° around each multiple of 90° for the four principal phases); the enlarged lunar disk reflects topocentric illumination and the projected bright-limb angle.
- Solar centre altitude at 0°, −6°, −12°, and −18° separates day, civil/nautical/astronomical twilight, and night (airless geometric positions, no refraction); high-latitude extrema over the local civil day determine polar day and polar night.

<a id="print"></a>

## 02 &nbsp; From screen to frame

**Start with the frame.** Under **Design**, choose A4 through A1, common photo sizes (20 × 30 cm to 60 × 90 cm), or enter custom dimensions (width 180–800 mm, height ≤ 1200 mm, aspect ratio 0.60–0.80).

| Use | Format | What to check |
| --- | --- | --- |
| Printing | PDF | Confirm finished size; enable **3 mm bleed on all sides** if required by your print shop; optional page 2 sky notes |
| Vector editing | SVG | All text outlined (zero `<text>` nodes); Celestial embeds a 5050² print JPEG; optional 3 mm bleed |
| Sharing | PNG | Trimmed image, 4000 px on the long edge (no bleed) |

Exports are RGB. An A2 print measures 420 × 594 mm trimmed, or 426 × 600 mm with 3 mm bleed on all sides. The preview always shows the trimmed composition.

<a id="start"></a>

## 03 &nbsp; Legacy web studio (Windows / Linux / Python)

Until native Windows/Linux installers arrive, you can still run the legacy Python 3.12–3.14 browser studio (original four editions):

| System | Set up once | Start the studio |
| --- | --- | --- |
| macOS | Double-click `Setup Star Map.command` | Double-click `Start Star Map.command` |
| Windows | Double-click `Setup Star Map.bat` | Double-click `Start Star Map.bat` |
| Linux | `bash setup-star-map.sh` | `bash start-star-map.sh` |

On minimal Debian/Ubuntu systems, install `libegl1 libgl1 libfontconfig1 fonts-dejavu-core fonts-noto-cjk`. Set `TPSM_MIRROR=cn` to bypass mirror probing and prioritize China mirrors. See [data mirrors](references/astronomy.md#data-mirrors).

<a id="skill"></a>

## 04 &nbsp; CLI & Agent Skill

- **v2.0 native Rust CLI (all 8 editions, zero Python)**: Build with `cargo build --release --manifest-path rust/Cargo.toml` to get the single-binary `starmap-cli` for direct `.starmap` export to SVG/PNG/PDF, offline city lookup, and cache inspection.
- **Agent Skill (Python)**: Place the repository in your agent’s skills directory and read [SKILL.md](SKILL.md) to generate maps via natural language.

```sh
python -m pip install -r requirements.txt
python scripts/generate.py --config examples/example-config.yaml --output output/Shanghai --format pdf
```

[Layouts and inks](references/design.md) · [Location and time](references/astronomy.md) · [Print sizes](references/print.md)

---

## Under the hood

[Run Studio regressions and CI checks locally](docs/studio-qa.md) · [v2.0 desktop verification report](docs/V20_M2_DESKTOP_REPORT.md)

<details>
<summary><strong>How are star positions calculated? What goes online?</strong></summary>

Desktop v2.0 and `starmap-core` run a 100% pure-Rust astronomy and print pipeline: native NAIF DAF/SPK Type 2 (JPL DE440s) ephemeris reader, ESA Hipparcos catalogue parser, IAU 2006 precession + IAU 2000B 77-term nutation, relativistic aberration and gravitational deflection (verified to 10⁻⁷°–10⁻⁵° against Skyfield and JPL Horizons), embedded cross-platform IANA time zones, `rustybuzz` + `ttf-parser` vector glyph outlining, `tiny-skia` rasterization, and single-pass `pdf-writer` prepress PDF generation—with zero Python or C++ Skia dependencies.

SHA-256 hashes for DE440s, Hipparcos, and Stellarium are verified before use with automatic mirror failover and atomic cache replacement. Once cached, maps render completely offline from coordinates and a time zone.

Privacy boundary: everything stays local by default. Queries are sent to OpenStreetMap Nominatim only when you explicitly click online search (or pass `--online` to CLI). Opening saved `.starmap` projects and offline city search never touch the network. Desktop v2.0 communicates solely over in-process Tauri IPC with zero listening TCP ports.

</details>

The code is available under the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for data, timezone, and font sources and terms.

<p align="center"><a href="#editions">↑ &nbsp; Back to top</a></p>
