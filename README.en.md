<p align="center">
  <img src="docs/images/sky-header.jpg" width="100%" alt="Time &amp; Place Star Map · Shanghai · 2024-01-01 · 20:00 UTC+8">
</p>

<h1 align="center">Time &amp; Place Star Map</h1>

<p align="center">
  <strong>Choose a night you remember. Put its sky on your wall.</strong><br>
  Map the stars above a place at a moment in time. Pick a palette, add a dedication and export a print from your local browser.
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

<a id="studio"></a>

## 02 &nbsp; Make your first map

The interface is in Chinese. The studio opens with an editable Shanghai example. Try a different layout or palette under **设计** (Design) to see how the same sky looks in each style.

![Studio example showing the print preview, layout, paper size and palette controls](docs/images/studio-1.4.png)

1. Choose **新建** (New). Under **时间与地点** (Time and place), enter the local date and time at the observing site. Click any date or time field to open its picker, type a value, or scroll over the focused field to adjust it.
2. Search for a place and select a result. Check the coordinates and time zone. You can also enter a place name, coordinates and time zone manually. If the clocks went back that day and the time occurs twice, choose the correct UTC offset.
3. Under **文字与星空** (Text and sky), edit the title, message and sky details. Click **生成星图** (Generate). Generate again after changing the time, location or text.
4. Under **设计** (Design), choose a layout, finished size and palette. Click **保存项目** (Save project) to download a `.starmap` file. Use **打开** (Open) to resume later. Generating a preview does not save the project.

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

<details>
<summary><strong>How are star positions calculated? What goes online?</strong></summary>

The renderer uses Skyfield, JPL ephemerides and the Hipparcos catalogue to calculate star positions. Daytime maps still show stars above the geometric horizon. The calculation excludes the effects of daylight, weather, terrain and light pollution on visibility. Constellation engravings and the Milky Way texture are decorative.

Astronomy data is cached locally. A place search sends the query to the Nominatim geocoding service. To skip that request, enter coordinates and an IANA time zone such as `Asia/Shanghai` manually. The studio listens on `127.0.0.1` by default. Keep it off the public internet.

</details>

The code is available under the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for data and artwork sources and terms.

<p align="center"><a href="#start">↑ &nbsp; Back to quick start</a></p>
