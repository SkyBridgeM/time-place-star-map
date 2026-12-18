"""Check every preset against the same sRGB thresholds as studio.js."""

import pytest

from time_place_star_map.export import DESIGN, PALETTES, settings
from time_place_star_map.render import EDITIONS


def luminance(color):
    def linear(channel):
        x = channel / 255
        return x / 12.92 if x < 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, bytes.fromhex(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = luminance(a) + 0.05, luminance(b) + 0.05
    return max(x / y, y / x)


def test_preset_grid():
    assert len(PALETTES) == len(DESIGN["paletteNames"]) == 12
    assert len(DESIGN["palettes"]) == len(DESIGN["dark"]) == len(PALETTES) - 1


@pytest.mark.parametrize("edition", EDITIONS)
@pytest.mark.parametrize("palette", PALETTES)
def test_preset_contrast(edition, palette):
    design = settings({"studio": {"edition": edition, "palette": palette}})
    paper, sky, stars, headline, detail, accent = design["colors"]
    assert contrast(sky, stars) >= 3
    assert contrast(paper, headline) >= 3
    assert contrast(paper, detail) >= 3
    if edition == "museum":
        assert contrast(paper, sky) >= 3
        assert contrast(sky, accent) >= 2
    if edition == "archive":
        assert contrast(sky, detail) >= 2
