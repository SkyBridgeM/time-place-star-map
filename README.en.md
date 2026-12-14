# Time & Place Star Map

[简体中文](README.md) · English · [Download source](https://github.com/SkyBridgeM/time-place-star-map/archive/refs/heads/main.zip) · [Changelog](CHANGELOG.md)

Choose a place and a local time to map the stars above the horizon at that moment. Add a title and a personal message, then lay out a print in your browser. The studio runs on your computer.

![Four sample designs for the same sky over Shanghai](docs/images/shanghai-designs.png)

Shanghai, 1 January 2024 at 20:00 (UTC+8). Sample designs from left to right are Museum, Editorial, Celestial and Archive. [View the studio interface](docs/images/studio-1.4.png)

## Run locally

Install Python 3.12–3.14, unzip the source and open the project folder. Stay online during setup and the first render to download dependencies and astronomy data.

| System | Set up once | Start the studio |
| --- | --- | --- |
| macOS | Double-click `Setup Star Map.command` | Double-click `Start Star Map.command` |
| Windows | Double-click `Setup Star Map.bat` | Double-click `Start Star Map.bat` |
| Linux | `bash setup-star-map.sh` | `bash start-star-map.sh` |

Keep the terminal open while you work. If your browser does not open automatically, visit the local address printed in the terminal. If macOS reports a permission error, run `chmod +x "Setup Star Map.command" "Start Star Map.command"` in the project folder.

## Make your first map

The interface is in Chinese. The studio opens with an editable Shanghai example. Try a different layout or palette under **设计** (Design) to see how the same sky looks in each style.

1. Choose **新建** (New). Under **时间与地点** (Time and place), enter the local date and time at the observing site. Click any date or time field to open its picker, type a value, or scroll over the focused field to adjust it.
2. Search for a place and select a result. Check the coordinates and time zone. You can also enter a place name, coordinates and time zone manually. If the clocks went back that day and the time occurs twice, choose the correct UTC offset.
3. Under **文字与星空** (Text and sky), edit the title, message and sky details. Click **生成星图** (Generate). Generate again after changing the time, location or text.
4. Under **设计** (Design), choose a layout, finished size and palette. Click **保存项目** (Save project) to download a `.starmap` file. Use **打开** (Open) to resume later. Generating a preview does not save the project.

## Choose an export

| Use | Format | What to check |
| --- | --- | --- |
| Printing | PDF | Confirm the finished size. Check **四周预留裁切边 3 mm** if your printer requires 3 mm bleed on all sides |
| Further design work | SVG | Type is outlined. Engravings and the Milky Way texture are raster elements. Optional 3 mm bleed |
| Sharing | PNG | Trimmed image, 2400 pixels on the long edge |

The studio exports in RGB. An A2 print measures 420 × 594 mm after trimming. With 3 mm bleed on each side, the document measures 426 × 600 mm. The preview always shows the trimmed composition.

## Astronomy and privacy

The renderer uses Skyfield, JPL ephemerides and the Hipparcos catalogue to calculate star positions. Daytime maps still show stars above the geometric horizon. The calculation excludes the effects of daylight, weather, terrain and light pollution on visibility. Constellation engravings and the Milky Way texture are decorative.

Astronomy data is cached locally. A place search sends the query to the Nominatim geocoding service. To skip that request, enter coordinates and an IANA time zone such as `Asia/Shanghai` manually. The studio listens on `127.0.0.1` by default. Keep it off the public internet.

## Command line and Codex

Activate a Python virtual environment in the project root. Check the output path in the [example configuration](examples/example-config.yaml) before running these commands. The example writes to `output/`.

```bash
python -m pip install -r requirements.txt
python scripts/preflight.py --config examples/example-config.yaml
python scripts/render_star_map.py --config examples/example-config.yaml
```

The CLI and Python API have their own presets called `framed`, `minimal` and `archive`. For Codex, see the [run guide](RUN_WITH_CODEX.md) and [skill instructions](SKILL.md).

## License

The code is available under the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for data and artwork sources and terms.
