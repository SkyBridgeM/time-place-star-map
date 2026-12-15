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


def image_layer(uri, colors, original, idx):
    with Image.open(BytesIO(base64.b64decode(uri.split(",", 1)[1]))) as image:
        if idx == 0:
            tint = Image.new("RGBA", image.size, "#" + colors[5])
            tint.putalpha(image.convert("L"))
            data = np.asarray(tint)
        else:
            data = np.array(image.convert("RGBA"))
            # Match the studio's radial background and two-tone Milky Way, in strips.
            h, w = data.shape[:2]
            bg = rgb(colors[0])
            base, delta, hi = (rgb(colors[i]) - rgb(original[i]) for i in (0, 1, 5))
            x2 = ((np.arange(w, dtype=np.float32) + 0.5) / w - 0.5) ** 2
            for start in range(0, h, 128):
                row = data[start : start + 128, :, :3]
                y = (
                    np.arange(start, start + len(row), dtype=np.float32) + 0.5
                ) / h - 0.5
                r = x2 + y[:, None] ** 2
                if any(colors[i] != original[i] for i in (0, 1, 5)):
                    green = row[:, :, 1:2].astype(np.float32)
                    light = np.clip((green - 19) / 62, 0, 1)
                    p = np.clip((green - 81) / 140, 0, 1)
                    shift = np.where(
                        (r > 0.1927)[:, :, None],
                        base * (1 - light) + hi * light,
                        delta * (0.55 + 0.45 * light) * (1 - p) + hi * p,
                    )
                    row[:] = np.clip(np.rint(row + shift), 0, 255)
                row[r > 0.244] = bg
    return skia.Image.fromarray(data, colorType=skia.ColorType.kRGBA_8888_ColorType)


def paint(canvas, items, design, table, unit, b):
    idx = design["id"]
    w, h = design["size"]
    colors = design["colors"]
    original = table["originals"][idx]
    roles = table["roles"][idx]
    scale = min(w / 420, h / 594)
    x, y = (w - 420 * scale) / 2, (h - 594 * scale) / 2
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
        return skia.Paint(
            AntiAlias=True, Color=(round(opacity * 255) << 24) | int(value, 16)
        )

    if idx == 3:
        canvas.drawCircle(
            210,
            253,
            172,
            skia.Paint(AntiAlias=True, Color=0xFF000000 | int(colors[1], 16)),
        )
    for item in items:
        if item[0] == "dot":
            _, cx, cy, r, c = item
            canvas.drawCircle(cx, cy, max(r, 0.09 / scale), brush(c, has_edge=bool(r)))
        elif item[0] == "img":
            _, left, top, width, height, uri = item
            image = image_layer(uri, colors, original, idx)
            canvas.drawImageRect(
                image,
                skia.Rect.MakeXYWH(left, top, width, height),
                skia.SamplingOptions(skia.FilterMode.kLinear),
            )
        else:
            _, commands, fill, edge, width, *order = item
            path = path_from_commands(commands)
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
                    path.offset(0, -0.55 * y / scale)
                if low > [438, 537, 449, 455][idx]:
                    path.offset(0, 0.55 * y / scale)
            if fill:
                canvas.drawPath(path, brush(fill, low, bool(edge)))
            if edge:
                stroke = brush(edge, low, True)
                stroke.setStyle(skia.Paint.kStroke_Style)
                stroke.setStrokeWidth(max(width, 0.115 / scale))
                canvas.drawPath(path, stroke)


def draw(items, design, table, fmt):
    w, h = design["size"]
    if fmt == "png":
        surface = skia.Surface(round(4000 * w / h), 4000)
        paint(surface.getCanvas(), items, design, table, 4000 / h, 0)
        return bytes(surface.makeImageSnapshot().encodeToData(skia.kPNG, 100))
    b = design["bleed"]
    width, height = (w + 2 * b) * PT, (h + 2 * b) * PT
    stream = skia.DynamicMemoryWStream()
    doc = skia.PDF.MakeDocument(stream)
    canvas = doc.beginPage(width, height)
    paint(canvas, items, design, table, PT, b)
    doc.endPage()
    doc.close()
    writer = PdfWriter()
    page = writer.add_page(PdfReader(BytesIO(bytes(stream.detachAsData()))).pages[0])
    page.mediabox = RectangleObject((0, 0, width, height))
    page.bleedbox = RectangleObject((0, 0, width, height))
    page.trimbox = RectangleObject((b * PT, b * PT, width - b * PT, height - b * PT))
    writer.create_viewer_preferences()
    writer.viewer_preferences.print_scaling = "/None"
    out = BytesIO()
    writer.write(out)
    return out.getvalue()
