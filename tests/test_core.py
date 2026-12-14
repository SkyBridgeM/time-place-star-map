from __future__ import annotations

import sys
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import render_star_map as renderer


def test_projection_orientation_and_unit_horizon() -> None:
    alt = np.array([0.0, 0.0, 0.0, 0.0])
    az = np.array([0.0, 90.0, 180.0, 270.0])
    x, y, r = renderer.sky_project(alt, az)
    assert np.allclose(r, 1.0)
    assert np.allclose(x, [0.0, -1.0, 0.0, 1.0], atol=1e-12)
    assert np.allclose(y, [1.0, 0.0, -1.0, 0.0], atol=1e-12)


def test_zenith_maps_to_center() -> None:
    x, y, r = renderer.sky_project(np.array([90.0]), np.array([123.0]))
    assert np.allclose([x[0], y[0], r[0]], [0.0, 0.0, 0.0])


def test_top_title_is_measured_and_keeps_a_safe_gap_from_circle() -> None:
    style = renderer.resolve_style_preset("framed")
    dimensions = renderer.resolve_print_dimensions({
        "paper_size": "A2",
        "orientation": "portrait",
        "dpi": 150,
        "bleed_mm": 0,
        "crop_marks": False,
    })
    fig = plt.figure(figsize=(dimensions.trim_width_mm / 25.4, dimensions.trim_height_mm / 25.4))
    try:
        base_top = 0.925
        base_bottom = base_top - 0.75 * dimensions.trim_width_mm / dimensions.trim_height_mm
        title_layout = renderer.resolve_top_title_layout(
            fig,
            title="NIGHT SKY",
            page_font="DejaVu Sans",
            title_size=30,
            circle_top=base_top,
            circle_bottom=base_bottom,
            trim_height_mm=dimensions.trim_height_mm,
            trim_bottom_fraction=0,
            safe_inset_mm=18,
            style=style,
            document_height_mm=dimensions.document_height_mm,
        )
        assert title_layout["sky_shift_mm"] > 0
        assert title_layout["circle_top_mm"] - title_layout["circle_bottom_mm"] == pytest.approx(315.0)
        assert title_layout["bottom"] - title_layout["circle_top"] == pytest.approx(
            title_layout["circle_gap_mm"] / dimensions.document_height_mm
        )
        lower = renderer.build_vertical_layout(
            fig,
            title="NIGHT SKY",
            message=None,
            metadata_lines=["Greenwich, London", "01 January 2026 · 22:00"],
            page_font="DejaVu Sans",
            sizes={"title": 30, "metadata": 13, "message": 10.5},
            circle_bottom=title_layout["circle_bottom"],
            circle_top=title_layout["circle_top"],
            trim_height_mm=dimensions.trim_height_mm,
            trim_bottom_fraction=0,
            safe_inset_mm=18,
            style=style,
            document_height_mm=dimensions.document_height_mm,
            content_width_px=fig.bbox.width,
            title_position="top",
            title_layout=title_layout,
        )
        assert lower["title_position"] == "top"
        assert lower["positions"]["title"] == pytest.approx(title_layout["center"])
        assert lower["title_bounds"]["bottom"] > lower["positions"]["metadata"]
        measured_directly = renderer.build_vertical_layout(
            fig,
            title="NIGHT SKY",
            message=None,
            metadata_lines=["Greenwich, London", "01 January 2026 · 22:00"],
            page_font="DejaVu Sans",
            sizes={"title": 30, "metadata": 13, "message": 10.5},
            circle_bottom=base_bottom,
            circle_top=base_top,
            trim_height_mm=dimensions.trim_height_mm,
            trim_bottom_fraction=0,
            safe_inset_mm=18,
            style=style,
            document_height_mm=dimensions.document_height_mm,
            content_width_px=fig.bbox.width,
            title_position="top",
        )
        assert measured_directly["title_bounds"]["sky_shift_mm"] > 0
        assert measured_directly["title_bounds"]["bottom"] - base_top + measured_directly["title_bounds"]["sky_shift_mm"] / dimensions.document_height_mm == pytest.approx(
            measured_directly["title_bounds"]["circle_gap_mm"] / dimensions.document_height_mm
        )
    finally:
        plt.close(fig)


def test_blank_top_title_preserves_original_sky_and_lower_stack() -> None:
    style = renderer.resolve_style_preset("framed")
    fig = plt.figure(figsize=(420 / 25.4, 594 / 25.4))
    try:
        kwargs = {
            "message": None,
            "metadata_lines": ["Greenwich, London", "01 January 2026 · 22:00"],
            "page_font": "DejaVu Sans",
            "sizes": {"title": 30, "metadata": 13, "message": 10.5},
            "circle_bottom": 0.925 - 0.75 * 420 / 594,
            "circle_top": 0.925,
            "trim_height_mm": 594,
            "trim_bottom_fraction": 0,
            "safe_inset_mm": 18,
            "style": style,
            "document_height_mm": 594,
            "content_width_px": fig.bbox.width,
        }
        original = renderer.build_vertical_layout(
            fig, title=None, title_position="bottom", **kwargs
        )
        for blank_title in (None, "", "   "):
            top_blank = renderer.build_vertical_layout(
                fig, title=blank_title, title_position="top", **kwargs
            )
            assert top_blank["positions"] == original["positions"]
            assert top_blank["safe_bottom"] == pytest.approx(original["safe_bottom"])
            assert top_blank["top"] == pytest.approx(original["top"])
    finally:
        plt.close(fig)


def test_dst_ambiguous_fold_requires_explicit_selection() -> None:
    with pytest.raises(ValueError, match="ambiguous"):
        renderer.parse_local_datetime("2024-11-03", "01:30", "America/New_York")
    first, first_utc = renderer.parse_local_datetime(
        "2024-11-03", "01:30", "America/New_York", fold=0
    )
    second, second_utc = renderer.parse_local_datetime(
        "2024-11-03", "01:30", "America/New_York", fold=1
    )
    assert first.utcoffset() != second.utcoffset()
    assert (second_utc - first_utc).total_seconds() == 3600
    assert first_utc.isoformat().endswith("05:30:00+00:00")
    assert second_utc.isoformat().endswith("06:30:00+00:00")


def test_dst_ambiguous_offset_selects_fold() -> None:
    local, utc = renderer.parse_local_datetime(
        "2024-11-03", "01:30", "America/New_York", utc_offset="-05:00"
    )
    assert local.fold == 1
    assert utc.isoformat().endswith("06:30:00+00:00")


def test_nonexistent_dst_local_time_fails() -> None:
    with pytest.raises(ValueError, match="nonexistent"):
        renderer.parse_local_datetime("2024-03-10", "02:30", "America/New_York")


@pytest.mark.parametrize("paper", ("A4", "A3", "A2", "A1"))
def test_pdf_and_svg_dimensions_are_physical(tmp_path: Path, paper: str) -> None:
    width_mm, height_mm = renderer.PAPER_MM[paper]
    expected_width_pt = width_mm * 72 / 25.4
    expected_height_pt = height_mm * 72 / 25.4
    fig = plt.figure(figsize=(width_mm / 25.4, height_mm / 25.4))
    try:
        svg_path = tmp_path / f"{paper}.svg"
        pdf_path = tmp_path / f"{paper}.pdf"
        fig.savefig(svg_path, format="svg", bbox_inches=None)
        fig.savefig(pdf_path, format="pdf", bbox_inches=None)
    finally:
        plt.close(fig)

    root = ET.parse(svg_path).getroot()
    assert float(root.attrib["width"].removesuffix("pt")) == pytest.approx(expected_width_pt)
    assert float(root.attrib["height"].removesuffix("pt")) == pytest.approx(expected_height_pt)

    match = re.search(
        rb"/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)\s*\]",
        pdf_path.read_bytes(),
    )
    assert match is not None
    assert float(match.group(1)) == pytest.approx(expected_width_pt)
    assert float(match.group(2)) == pytest.approx(expected_height_pt)


def test_bleed_is_explicit_in_print_config() -> None:
    cfg = {
        "event": {
            "date": "2026-01-01",
            "time": "22:00",
            "place": "Test place",
            "latitude": 0,
            "longitude": 0,
            "timezone": "UTC",
        },
        "print": {"paper_size": "A4", "bleed_mm": 3},
    }
    resolved = renderer.resolve_config(cfg)
    assert resolved["print"]["bleed_mm"] == 3
    trim_w, trim_h = renderer.PAPER_MM[resolved["print"]["paper_size"]]
    assert (trim_w + 2 * resolved["print"]["bleed_mm"], trim_h + 2 * resolved["print"]["bleed_mm"]) == (216.0, 303.0)


@pytest.mark.parametrize(
    ("paper", "expected"),
    [("A4", (210.0, 297.0)), ("A3", (297.0, 420.0)),
     ("A2", (420.0, 594.0)), ("A1", (594.0, 841.0))],
)
def test_resolved_preset_dimensions_are_centralised(paper: str, expected: tuple[float, float]) -> None:
    dims = renderer.resolve_print_dimensions({
        "paper_size": paper, "orientation": "portrait", "dpi": 150,
        "bleed_mm": 0, "crop_marks": False,
    })
    assert dims.size_mode == "preset"
    assert (dims.trim_width_mm, dims.trim_height_mm) == expected
    assert (dims.document_width_mm, dims.document_height_mm) == expected


@pytest.mark.parametrize("width, height", [(500, 700), (400, 600)])
def test_custom_dimensions_keep_exact_trim_and_document(width: float, height: float) -> None:
    dims = renderer.resolve_print_dimensions({
        "paper_size": "custom", "width_mm": width, "height_mm": height,
        "orientation": "portrait", "dpi": 150, "bleed_mm": 0, "crop_marks": False,
    })
    assert dims.size_mode == "custom"
    assert dims.trim_width_mm == pytest.approx(width)
    assert dims.trim_height_mm == pytest.approx(height)
    assert dims.document_width_mm == pytest.approx(width)
    assert dims.document_height_mm == pytest.approx(height)


def test_custom_bleed_pdf_media_and_trim_boxes(tmp_path: Path) -> None:
    dims = renderer.resolve_print_dimensions({
        "paper_size": "custom", "width_mm": 500, "height_mm": 700,
        "orientation": "portrait", "dpi": 150, "bleed_mm": 3, "crop_marks": False,
    })
    pdf_path = tmp_path / "bleed.pdf"
    fig = plt.figure(figsize=(dims.document_width_mm / 25.4, dims.document_height_mm / 25.4))
    try:
        fig.savefig(pdf_path, format="pdf", bbox_inches=None)
    finally:
        plt.close(fig)
    boxes = renderer.apply_pdf_boxes(pdf_path, dims)
    page = PdfReader(str(pdf_path)).pages[0]
    assert float(page.mediabox.width) == pytest.approx(dims.document_width_pt)
    assert float(page.mediabox.height) == pytest.approx(dims.document_height_pt)
    assert float(page.trimbox.width) == pytest.approx(dims.trim_width_pt)
    assert float(page.trimbox.height) == pytest.approx(dims.trim_height_pt)
    bleed_pt = 3 * 72 / 25.4
    assert float(page.trimbox.left) == pytest.approx(bleed_pt)
    assert boxes["media_box_pt"][2] == pytest.approx(dims.document_width_pt)


def test_custom_png_dimensions_match_written_raster(tmp_path: Path) -> None:
    dims = renderer.resolve_print_dimensions({
        "paper_size": "custom", "width_mm": 500, "height_mm": 700,
        "orientation": "portrait", "dpi": 24, "bleed_mm": 0, "crop_marks": False,
    })
    png_path = tmp_path / "custom.png"
    fig = plt.figure(figsize=(dims.document_width_mm / 25.4, dims.document_height_mm / 25.4))
    try:
        fig.savefig(png_path, format="png", dpi=24, bbox_inches=None)
    finally:
        plt.close(fig)
    width_px, height_px = renderer.read_png_dimensions(png_path)
    assert width_px == round(dims.document_width_mm / 25.4 * 24)
    assert height_px == round(dims.document_height_mm / 25.4 * 24)


def test_custom_ratio_boundaries_and_extreme_ratio_failure() -> None:
    for width, height in ((300, 500), (400, 500)):
        dims = renderer.resolve_print_dimensions({
            "paper_size": "custom", "width_mm": width, "height_mm": height,
            "orientation": "portrait", "dpi": 150, "bleed_mm": 0, "crop_marks": False,
        })
        assert dims.trim_width_mm / dims.trim_height_mm == pytest.approx(width / height)
    with pytest.raises(ValueError, match="ratio"):
        renderer.resolve_print_dimensions({
            "paper_size": "custom", "width_mm": 200, "height_mm": 1000,
            "orientation": "portrait", "dpi": 150, "bleed_mm": 0, "crop_marks": False,
        })


def test_custom_resolved_config_roundtrip_and_responsive_metrics() -> None:
    cfg = {
        "event": {
            "date": "2026-01-01", "time": "22:00", "place": "Test place",
            "latitude": 0, "longitude": 0, "timezone": "UTC",
        },
        "print": {
            "paper_size": "custom", "width_mm": 500, "height_mm": 700,
            "orientation": "portrait", "dpi": 150, "bleed_mm": 3,
            "crop_marks": False,
        },
    }
    resolved = renderer.resolve_config(cfg)
    assert resolved["schema_version"] == renderer.SCHEMA_VERSION
    assert resolved["print"]["size_mode"] == "custom"
    assert resolved["print"]["trim_width_mm"] == 500.0
    assert resolved["print"]["document_height_mm"] == 706.0
    metrics = resolved["print"]["responsive_metrics"]
    framed_max_labels = int(renderer.resolve_style_preset("framed")["constellations"]["max_labels"])
    assert metrics["label_limits"]["constellation"] >= framed_max_labels
    replayed = renderer.resolve_config(resolved)
    assert replayed["print"] == resolved["print"]


def test_responsive_circle_is_safe_and_a4_factor_is_exact() -> None:
    style = renderer.load_yaml(renderer.STYLE_PATH)
    a4 = renderer.resolve_print_dimensions({
        "paper_size": "A4", "orientation": "portrait", "dpi": 150,
        "bleed_mm": 0, "crop_marks": False,
    })
    custom = renderer.resolve_print_dimensions({
        "paper_size": "custom", "width_mm": 400, "height_mm": 600,
        "orientation": "portrait", "dpi": 150, "bleed_mm": 0, "crop_marks": False,
    })
    a4_metrics = renderer.responsive_metrics(a4, style)
    custom_metrics = renderer.responsive_metrics(custom, style)
    assert a4_metrics["detail_scale"] == pytest.approx(1.0)
    assert a4_metrics["circle_diameter_page_width"] == pytest.approx(0.75)
    assert custom_metrics["circle_diameter_page_width"] != pytest.approx(0.75)
    assert custom_metrics["circle_diameter_mm"] <= custom.trim_width_mm - 2 * style["border"]["inset_mm"]


def test_typography_custom_uses_trim_area_and_role_minimums() -> None:
    style = renderer.load_yaml(renderer.STYLE_PATH)
    custom = renderer.resolve_print_dimensions({
        "paper_size": "custom", "width_mm": 400, "height_mm": 600,
        "orientation": "portrait", "dpi": 150, "bleed_mm": 0, "crop_marks": False,
    })
    sizes = renderer.typography_sizes(custom, style)
    spec = style["typography"]
    assert sizes["title"] >= spec["title_min_pt"]
    assert sizes["metadata"] >= spec["metadata_min_pt"]
    assert sizes["message"] >= spec["message_min_pt"]
    assert sizes["label"] >= spec["label_min_pt"]


def test_typography_uses_soft_scale_and_minimums() -> None:
    values = [renderer.scale_pt(15, paper, "title", renderer.DEFAULT_TYPOGRAPHY) for paper in ("A4", "A3", "A2", "A1")]
    assert values[0] >= renderer.DEFAULT_TYPOGRAPHY["title_min_pt"]
    assert values == sorted(values)
    assert values[0] > 7.5  # no square-root collapse to half-size on A4


def test_no_message_means_no_message_layout_block() -> None:
    fig = plt.figure(figsize=(4, 6))
    try:
        layout = renderer.build_vertical_layout(
            fig,
            title="NIGHT SKY",
            message=None,
            metadata_lines=["Place", "01 January 2026 · 22:00"],
            page_font="DejaVu Sans",
            sizes={"title": 15, "metadata": 8.5, "message": 10.5, "label": 4.8},
            circle_bottom=0.40,
            trim_height_mm=594,
            trim_bottom_fraction=0.0,
            safe_inset_mm=16,
            style=renderer.load_yaml(renderer.STYLE_PATH),
        )
        assert layout["message_lines"] == []
        assert "message" not in layout["positions"]
    finally:
        plt.close(fig)


def test_message_that_cannot_fit_fails_explicitly() -> None:
    fig = plt.figure(figsize=(4, 6))
    try:
        with pytest.raises(ValueError, match="do not fit"):
            renderer.build_vertical_layout(
                fig,
                title="NIGHT SKY",
                message="A very long archival message that intentionally fills the available lower typography area. " * 30,
                metadata_lines=["Place", "01 January 2026 · 22:00"],
                page_font="DejaVu Sans",
                sizes={"title": 15, "metadata": 8.5, "message": 10.5, "label": 4.8},
                circle_bottom=0.40,
                trim_height_mm=594,
                trim_bottom_fraction=0.0,
                safe_inset_mm=16,
                style=renderer.load_yaml(renderer.STYLE_PATH),
            )
    finally:
        plt.close(fig)


def test_resolved_config_contains_reproducible_event_and_display() -> None:
    cfg = {
        "event": {
            "date": "2026-01-01",
            "time": "22:00",
            "place": "Test place",
            "display_place": "Archive room",
            "latitude": 51.5,
            "longitude": -0.1,
            "timezone": "Europe/London",
        },
        "poster": {"title": "NIGHT SKY", "custom_message": None, "paper_size": "A4"},
    }
    resolved = renderer.resolve_config(cfg)
    assert resolved["event"]["resolved_coordinates"] == {
        "latitude_deg": 51.5,
        "longitude_deg": -0.1,
    }
    assert resolved["event"]["utc_time"]
    assert resolved["event"]["fold"] == 0
    assert resolved["display_metadata"]["title"] == "NIGHT SKY"
    assert resolved["print"]["paper_size"] == "A4"
    replayed = renderer.resolve_config(resolved)
    for key in ("event", "display_metadata", "astronomy", "visual", "print"):
        assert replayed[key] == resolved[key]


def test_bbox_collision_is_real_box_overlap() -> None:
    a = matplotlib.transforms.Bbox.from_bounds(0, 0, 10, 10)
    b = matplotlib.transforms.Bbox.from_bounds(9, 9, 10, 10)
    c = matplotlib.transforms.Bbox.from_bounds(20, 20, 3, 3)
    assert renderer.bbox_overlaps(a, b)
    assert not renderer.bbox_overlaps(a, c)


def test_cjk_detection_covers_han_kana_hangul() -> None:
    assert renderer.contains_cjk("中文")
    assert renderer.contains_cjk("かな")
    assert renderer.contains_cjk("한글")


def test_polaris_meridian_sanity() -> None:
    # Use the spherical-altitude equation at upper culmination with Polaris'
    # J2000 declination. This is a real astronomy sanity check without a
    # network catalogue dependency; precession remains well inside 1 degree.
    latitude = 39.9
    declination = 89.2641
    lat_rad = np.deg2rad(latitude)
    dec_rad = np.deg2rad(declination)
    altitude = np.rad2deg(
        np.arcsin(np.sin(lat_rad) * np.sin(dec_rad) + np.cos(lat_rad) * np.cos(dec_rad))
    )
    assert abs(altitude - latitude) < 1.0
    x, y, radius = renderer.sky_project(np.array([altitude]), np.array([0.0]))
    assert x[0] == pytest.approx(0.0)
    assert y[0] == pytest.approx(radius[0])
