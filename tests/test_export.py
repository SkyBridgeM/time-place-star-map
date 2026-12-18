"""Offline integration checks for Studio and the file-only skill."""

import sys
from io import BytesIO
from pathlib import Path

import pytest
import yaml
from PIL import Image
from pypdf import PdfReader

from scripts import generate as cli
from time_place_star_map import render
from time_place_star_map.export import DESIGN, PALETTES, generate, settings
from time_place_star_map.render import EDITIONS


@pytest.fixture
def config():
    return yaml.safe_load(
        (Path(__file__).parents[1] / "examples/example-config.yaml").read_text(
            encoding="utf-8"
        )
    )


@pytest.fixture
def layers(monkeypatch):
    def build(event, edition, heading, message, options):
        return {
            "items": [
                ["dot", 210, 297, 4, ["#fff2ca", 1]],
                ["path", "M10 10L20 10L20 20Z", ["#183a30", 1], None, 0, 20],
            ]
        }

    monkeypatch.setattr(render, "build", build)


@pytest.mark.parametrize("edition", EDITIONS)
@pytest.mark.parametrize("palette", PALETTES)
def test_palette_matches_studio(edition, palette):
    design = settings({"studio": {"edition": edition, "palette": palette}})
    index = design["id"]
    assert DESIGN["editions"][index].lower() == edition
    expected = (
        DESIGN["originals"][index]
        if palette == "original"
        else DESIGN["dark" if index >= 2 else "palettes"][PALETTES.index(palette) - 1]
    )
    assert design["colors"] == expected


@pytest.mark.parametrize(
    "size,w,h",
    [
        ("A4", 210, 297),
        ("A3", 297, 420),
        ("A2", 420, 594),
        ("A1", 594, 841),
        ("custom", 300, 400),
    ],
)
def test_print_size_with_bleed(config, layers, size, w, h):
    config["print"] = dict(paper_size=size, width_mm=w, height_mm=h, bleed_mm=3)
    result = generate(config, ("pdf",))
    assert list(result) == ["pdf"]
    page = PdfReader(BytesIO(result["pdf"])).pages[0]
    for box, expected in [
        (page.mediabox, (0, 0, w + 6, h + 6)),
        (page.trimbox, (3, 3, w + 3, h + 3)),
        (page.bleedbox, (0, 0, w + 6, h + 6)),
    ]:
        assert [float(x) * 25.4 / 72 for x in box] == pytest.approx(expected, abs=0.01)
    assert b" m" in page.get_contents().get_data()


def test_png_uses_trim_and_custom_ink(config, layers):
    config["print"] = dict(paper_size="custom", width_mm=300, height_mm=400, bleed_mm=3)
    config["studio"]["inks"] = [
        "#112244",
        "113344",
        "ffaa00",
        "ff3300",
        "7700ff",
        "000000",
    ]
    files = generate(config)
    assert list(files) == ["png"]
    with Image.open(BytesIO(files["png"])) as img:
        assert img.size == (3000, 4000)
        assert img.getpixel((0, 0))[:3] == (17, 34, 68)
        assert img.getpixel((1500, 2000))[:3] == (255, 170, 0)


@pytest.mark.parametrize(
    "update",
    [
        {"studio": {"edition": "unknown"}},
        {"studio": {"edition": "museum", "inks": ["f00"]}},
        {"print": {"paper_size": "custom", "width_mm": 300, "height_mm": 350}},
        {"print": {"bleed_mm": 5}},
        {"print": {"paper_size": "A0"}},
    ],
)
def test_invalid_design_before_calculation(config, update):
    with pytest.raises(ValueError):
        generate(config | update)


def test_ambiguous_time_not_rendered(config):
    config["event"] = dict(
        date="2024-10-27",
        time="01:30",
        place="London",
        latitude=51.5,
        longitude=-0.12,
        timezone="Europe/London",
    )
    with pytest.raises(ValueError, match="fold"):
        generate(config)


def test_existing_project_never_sends_a_location_query(config):
    for key in ("latitude", "longitude"):
        del config["event"][key]
    with pytest.raises(ValueError, match="coordinates"):
        generate({"config": config})


def test_cli_only_writes_requested_file_and_preserves_existing(
    tmp_path, monkeypatch, layers
):
    example = Path(__file__).parents[1] / "examples/example-config.yaml"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "generate.py",
            "--config",
            str(example),
            "--format",
            "pdf",
            "--output",
            str(tmp_path / "map"),
        ],
    )
    cli.main()
    assert list(tmp_path.iterdir()) == [tmp_path / "map.pdf"]
    before = (tmp_path / "map.pdf").read_bytes()
    with pytest.raises(SystemExit):
        cli.main()
    assert (tmp_path / "map.pdf").read_bytes() == before


@pytest.mark.parametrize("fmt", ["pdf", "png"])
def test_small_lettering_rejected_at_trim_size(config, monkeypatch, fmt):
    monkeypatch.setattr(
        render, "build", lambda *args: {"items": [], "min_scale": {"寄语": 0.505}}
    )
    config["print"] = {"paper_size": "A4", "bleed_mm": 3}
    with pytest.raises(ValueError, match="寄语.*8 pt"):
        generate(config, (fmt,))
