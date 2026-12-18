"""Paint the portable Studio layers with Skia, in physical millimetres."""

import base64
import re
from io import BytesIO

import numpy as np
import skia
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject

PT = 72 / 25.4
SEGMENTS = re.compile(r"([MLCZ])([^MLCZ]*)")


def path_from_commands(commands):
    path = skia.Path()
    ops = {"M": path.moveTo, "L": path.lineTo, "C": path.cubicTo, "Z": path.close}
    for kind, coords in SEGMENTS.findall(commands):
        ops[kind](*map(float, coords.split()))
    return path


def rgb(hexcode):
    return np.array(list(bytes.fromhex(hexcode)), dtype=np.float32)


def _image_layer_array(uri, colors, original, idx, *, channels=4):
    raw = base64.b64decode(uri.split(",", 1)[1])
    with Image.open(BytesIO(raw)) as image:
        del raw
        w, h = image.size
        if idx == 0:
            data = np.empty((h, w, 4), dtype=np.uint8)
            data[:, :, :3] = tuple(bytes.fromhex(colors[5]))
            gray = image.convert("L")
            try:
                data[:, :, 3] = np.frombuffer(gray.tobytes(), dtype=np.uint8).reshape(h, w)
            finally:
                gray.close()
            return data
        src_img = image if image.mode == "RGB" else image.convert("RGB")
        try:
            data = np.empty((h, w, channels), dtype=np.uint8)
            if channels == 4:
                data[:, :, 3] = 255
            # Match the studio's radial background and two-tone Milky Way, in strips.
            bg = np.array(list(bytes.fromhex(colors[0])), dtype=np.uint8)
            recolor = any(colors[i] != original[i] for i in (0, 1, 5))
            if recolor:
                base, delta, hi = (rgb(colors[i]) - rgb(original[i]) for i in (0, 1, 5))
            x2 = ((np.arange(w, dtype=np.float32) + 0.5) / w - 0.5) ** 2
            for start in range(0, h, 128):
                end = min(start + 128, h)
                strip = src_img.crop((0, start, w, end))
                src = np.frombuffer(strip.tobytes(), dtype=np.uint8).reshape(end - start, w, 3)
                strip.close()
                row = data[start:end, :, :3]
                y = (np.arange(start, end, dtype=np.float32) + 0.5) / h - 0.5
                r = x2 + y[:, None] ** 2
                if recolor:
                    green = src[:, :, 1:2].astype(np.float32)
                    light = np.clip((green - 19) / 62, 0, 1)
                    p = np.clip((green - 81) / 140, 0, 1)
                    shift = np.where(
                        (r > 0.1927)[:, :, None],
                        base * (1 - light) + hi * light,
                        delta * (0.55 + 0.45 * light) * (1 - p) + hi * p,
                    )
                    row[:] = np.clip(np.rint(src + shift), 0, 255)
                else:
                    row[:] = src
                row[r > 0.244] = bg
        finally:
            if src_img is not image:
                src_img.close()
    return data


def image_layer(uri, colors, original, idx):
    return _image_layer_array(uri, colors, original, idx, channels=4)


def _encode_rgb_jpeg(pixels):
    h, w = pixels.shape[:2]
    buf = BytesIO()
    bitmap = Image.frombuffer("RGB", (w, h), pixels, "raw", "RGB", 0, 1)
    try:
        bitmap.save(buf, "JPEG", quality=98, subsampling=0)
    finally:
        bitmap.close()
    return buf.getvalue()


def paint(canvas, items, design, table, unit, b, *, embed_jpeg=False):
    idx = design["id"]
    w, h = design["size"]
    colors = design["colors"]
    original = table["originals"][idx]
    roles = table["roles"][idx]
    scale = min(w / 420, h / 594)
    x, y = (w - 420 * scale) / 2, (h - 594 * scale) / 2
    svg = canvas is None
    if svg:
        width, height = w + 2 * b, h + 2 * b
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm" '
            f'viewBox="0 0 {width} {height}">',
            f'<rect width="100%" height="100%" fill="#{colors[0]}"/>',
            f'<g transform="translate({x+b} {y+b}) scale({scale})">',
        ]
    else:
        canvas.clear(0xFF000000 | int(colors[0], 16))
        canvas.translate((x + b) * unit, (y + b) * unit)
        canvas.scale(scale * unit, scale * unit)

    def brush(spec, low=0, has_edge=False):
        code, opacity = spec
        role = roles.get(code)
        if idx == 1 and role == 1 and not has_edge:
            role = 3
        if idx == 0 and role == 1 and low > 430 and colors[3] != original[3]:
            role = 3
        value = (
            colors[role]
            if role is not None and colors[role] != original[role]
            else code[1:]
        )
        if svg:
            return f'#{value}', opacity
        return skia.Paint(
            AntiAlias=True, Color=(round(opacity * 255) << 24) | int(value, 16)
        )

    def circle(cx, cy, radius, color):
        if svg:
            value, alpha = color
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{value}" opacity="{alpha}"/>')
        else:
            canvas.drawCircle(cx, cy, radius, color)

    if idx == 3:
        circle(210, 253, 172, ("#" + colors[1], 1) if svg else
               skia.Paint(AntiAlias=True, Color=0xFF000000 | int(colors[1], 16)))
    for item in items:
        if item[0] == "dot":
            _, cx, cy, r, c = item
            circle(cx, cy, max(r, 0.09 / scale), brush(c, has_edge=bool(r)))
        elif item[0] == "img":
            _, left, top, width, height, uri = item
            if svg:
                pixels = _image_layer_array(
                    uri, colors, original, idx, channels=4 if idx == 0 else 3
                )
                if idx == 0:
                    buf = BytesIO()
                    bitmap = Image.frombuffer(
                        "RGBA", (pixels.shape[1], pixels.shape[0]), pixels, "raw", "RGBA", 0, 1
                    )
                    try:
                        bitmap.save(buf, "PNG")
                    finally:
                        bitmap.close()
                    del pixels
                    encoded = base64.b64encode(buf.getbuffer()).decode("ascii")
                    mime = "image/png"
                else:
                    if idx == 2 and (pixels.shape[1], pixels.shape[0]) != (5050, 5050):
                        raise ValueError("Expected print-resolution Celestial texture.")
                    jpeg = _encode_rgb_jpeg(pixels)
                    del pixels
                    encoded = base64.b64encode(jpeg).decode("ascii")
                    del jpeg
                    mime = "image/jpeg"
                parts.append(f'<image x="{left}" y="{top}" width="{width}" height="{height}" '
                             f'href="data:{mime};base64,{encoded}"/>')
                continue
            if embed_jpeg and idx != 0:
                pixels = _image_layer_array(uri, colors, original, idx, channels=3)
                jpeg = _encode_rgb_jpeg(pixels)
                del pixels
                image = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(jpeg))
                del jpeg
                canvas.drawImageRect(
                    image,
                    skia.Rect.MakeXYWH(left, top, width, height),
                    skia.SamplingOptions(skia.FilterMode.kLinear),
                )
                del image
                continue
            pixels = _image_layer_array(uri, colors, original, idx, channels=4)
            image = skia.Image.fromarray(
                pixels, colorType=skia.ColorType.kRGBA_8888_ColorType, copy=False
            )
            canvas.drawImageRect(
                image,
                skia.Rect.MakeXYWH(left, top, width, height),
                skia.SamplingOptions(skia.FilterMode.kLinear),
            )
            del image, pixels
        else:
            _, commands, fill, edge, width, *order = item
            dy = 0
            first = re.match(r"^M[^ ]+ ([0-9.-]+)", commands)
            low = float(first[1]) if first else 0
            if (
                y > 0
                and first
                and (
                    (not edge and fill and order == [20])
                    or (edge and order == [8] and low > 450)
                )
            ):
                if low < [44, 136, 41, 54][idx]:
                    dy = -0.55 * y / scale
                if low > [438, 537, 449, 455][idx]:
                    dy = 0.55 * y / scale
            line_width = max(width, 0.115 / scale) if edge else 0
            interior = brush(fill, low, bool(edge)) if fill else None
            stroke = brush(edge, low, True) if edge else None
            if svg:
                fc, fa = interior or ("none", 1)
                sc, sa = stroke or ("none", 1)
                parts.append(f'<path d="{commands}" transform="translate(0 {dy})" '
                             f'fill="{fc}" fill-opacity="{fa}" stroke="{sc}" '
                             f'stroke-opacity="{sa}" stroke-width="{line_width}"/>')
                continue
            path = path_from_commands(commands)
            if dy:
                path.offset(0, dy)
            if fill:
                canvas.drawPath(path, interior)
            if edge:
                stroke.setStyle(skia.Paint.kStroke_Style)
                stroke.setStrokeWidth(line_width)
                canvas.drawPath(path, stroke)
    if svg:
        parts.append("</g></svg>")
        return "".join(parts).encode()


def draw(items, design, table, fmt, notes=None):
    w, h = design["size"]
    if fmt == "png":
        surface = skia.Surface(round(4000 * w / h), 4000)
        paint(surface.getCanvas(), items, design, table, 4000 / h, 0)
        out = bytes(surface.makeImageSnapshot().encodeToData(skia.kPNG, 100))
        del surface
        return out
    b = design["bleed"]
    if fmt == "svg":
        return paint(None, items, design, table, 1, b)
    width, height = (w + 2 * b) * PT, (h + 2 * b) * PT
    stream = skia.DynamicMemoryWStream()
    doc = skia.PDF.MakeDocument(stream)
    canvas = doc.beginPage(width, height)
    paint(canvas, items, design, table, PT, b, embed_jpeg=True)
    doc.endPage()
    if notes:
        paint_notes(doc.beginPage(width, height), notes, w, h, b)
        doc.endPage()
    doc.close()
    raw_pdf = bytes(stream.detachAsData())
    del doc, stream
    writer = PdfWriter()
    for source in PdfReader(BytesIO(raw_pdf)).pages:
        page = writer.add_page(source)
        page.mediabox = RectangleObject((0, 0, width, height))
        page.bleedbox = RectangleObject((0, 0, width, height))
        page.trimbox = RectangleObject(
            (b * PT, b * PT, width - b * PT, height - b * PT)
        )
    del raw_pdf
    writer.create_viewer_preferences()
    writer.viewer_preferences.print_scaling = "/None"
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def paint_notes(canvas, notes, w, h, bleed):
    from matplotlib.transforms import Affine2D

    from .artwork import encode, positioned_text, text_bounds

    scale = min(w / 420, h / 594)
    canvas.clear(0xFFFAF7EF)
    canvas.translate(
        PT * (bleed + (w - 420 * scale) / 2), PT * (bleed + (h - 594 * scale) / 2)
    )
    canvas.scale(PT * scale, PT * scale)
    ink = skia.Paint(AntiAlias=True, Color=0xFF163D35)
    accent = skia.Paint(AntiAlias=True, Color=0xFF87572C, StrokeWidth=0.45)

    def text(y, label, size=8, right=False, paint=ink, left=32, limit=356):
        size = min(size, limit / text_bounds(label, "h").width) if label else size
        if size * scale * PT < 8:
            raise ValueError("解读文字在此尺寸下小于 8 pt，请选择更大尺寸。")
        for path, dx in positioned_text(
            388 if right else left, label, size, "h", "right" if right else "left", 0
        ):
            canvas.drawPath(
                path_from_commands(
                    encode(path, Affine2D().scale(1, -1).translate(dx, y))
                ),
                paint,
            )

    text(49, notes["title"], 18, limit=280)
    text(48, notes["page"], 7, True, accent)
    text(69, notes["stamp"], 8)
    canvas.drawLine(32, 81, 388, 81, accent)
    text(100, notes["axes"], 7, True, accent)
    y = 100
    for title, rows in notes["groups"]:
        text(y, title, 9, paint=accent)
        for name, value in rows:
            y += 15
            text(y, name, limit=245 if value else 356)
            text(y, value, right=True, limit=105)
        y += 23
    canvas.drawLine(32, 317, 388, 317, accent)
    text(339, notes["key"], 10, paint=accent)
    for i, line in enumerate(notes["legend"]):
        y = 358 + 14 * i
        text(y, line["label"], 7.6, left=48, limit=340)
        canvas.save()
        canvas.translate(32, y - 8)
        canvas.drawRect(skia.Rect.MakeWH(11, 11), ink)
        canvas.translate(0.5, 0.5)
        for key, style in [
            ("fill", skia.Paint.kFill_Style),
            ("stroke", skia.Paint.kStroke_Style),
        ]:
            if line[key]:
                brush = skia.Paint(
                    AntiAlias=True, Color=0xFFFFF5D9, Style=style, StrokeWidth=0.55
                )
                canvas.drawPath(path_from_commands(line[key]), brush)
        canvas.restore()
    canvas.drawLine(32, 476, 388, 476, accent)
    for i, line in enumerate(notes["guidance"]):
        text(496 + 13 * i if len(notes["guidance"]) > 4 else 499 + 15 * i, line, 7.4)
