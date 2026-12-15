"""Dynamic studio artwork in millimetres, rendered into portable drawing layers."""

import base64
import io
import math
import tempfile
from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from fontTools.ttLib import TTFont
from matplotlib import font_manager
from matplotlib.collections import LineCollection, PathCollection
from matplotlib.colors import to_hex, to_rgb, to_rgba
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, PathPatch, Polygon
from matplotlib.path import Path as MPath
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D
from PIL import Image
from skyfield.api import Star, wgs84

from . import astronomy as r


def paint(c):
    if len(c) == 0 or c[3] == 0:
        return None
    return [to_hex(c), round(float(c[3]), 3)]


def encode(path, transform):
    d = []
    last = None
    for s, k in path.iter_segments(transform, simplify=False, curves=True):
        if k == MPath.CLOSEPOLY:
            d.append("Z")
            continue
        if k == MPath.CURVE3:
            a, b, end = s[:2], s[:2], s[2:]
            s = np.r_[(last + 2 * a) / 3, (end + 2 * b) / 3, end]
            k = MPath.CURVE4
        d.append(
            {1: "M", 2: "L", 4: "C"}[k]
            + " ".join(f"{x:.3f}".rstrip("0").rstrip(".") for x in s)
        )
        last = s[-2:]
    return "".join(d)


@lru_cache(maxsize=1)
def font_files():
    files = {}
    holder = tempfile.TemporaryDirectory(prefix="starmap-fonts-")
    for k, src, idx in [
        ("b", "Baskerville", 0),
        ("i", "Baskerville", 2),
        ("d", "Didot", 0),
        ("D", "Didot", 2),
        ("h", "HelveticaNeue", 0),
        ("H", "HelveticaNeue", 1),
        ("c", "Songti", 6),
        ("B", "Songti", 0),
    ]:
        p = Path("/System/Library/Fonts") / (src + ".ttc")
        if not p.exists():
            p = p.parent / "Supplemental" / p.name
        if p.exists():
            dest = Path(holder.name) / (k + "-" + str(idx) + ".ttf")
            with TTFont(p, fontNumber=idx) as font:
                font.save(dest)
            files[k] = FontProperties(fname=str(dest))
        else:
            files[k] = FontProperties(
                family="DejaVu Sans" if k in "hH" else "DejaVu Serif",
                weight="bold" if k.isupper() else "normal",
                style="italic" if k == "i" else "normal",
            )
    files["m"] = FontProperties(family="DejaVu Sans Mono")
    return files, holder


@lru_cache(maxsize=128)
def font_for(key, text):
    prop = font_files()[0][key]
    if text.isascii() or r.font_supports_text(
        prop.get_file() or font_manager.findfont(prop), text
    ):
        return prop
    return FontProperties(family=r.choose_font(text))


u = 72 / 25.4


def layers_for(ax, i):
    items = []
    inv = ax.transData.inverted()
    for artist in sorted(
        [*ax.patches, *ax.collections, *ax.lines, *ax.images],
        key=lambda t: t.get_zorder(),
    ):
        t = artist.get_transform() + inv
        if isinstance(artist, PathCollection):
            for (x, h), a, c in zip(
                artist.get_offsets(), artist.get_sizes(), artist.get_facecolors()
            ):
                items.append(
                    [
                        "dot",
                        round(float(x), 3),
                        round(float(h), 3),
                        round(float(a**0.5 / u / 2), 3),
                        paint(c),
                    ]
                )
        elif isinstance(artist, LineCollection):
            d = "".join(encode(p, t) for p in artist.get_paths())
            items.append(
                [
                    "path",
                    d,
                    None,
                    paint(artist.get_colors()[0]),
                    round(float(artist.get_linewidths()[0] / u), 3),
                ]
            )
        elif isinstance(artist, Line2D):
            items.append(
                [
                    "path",
                    encode(artist.get_path(), t),
                    None,
                    paint(to_rgba(artist.get_color(), artist.get_alpha())),
                    round(artist.get_linewidth() / u, 3),
                    artist.get_zorder(),
                ]
            )
        elif artist in ax.images:
            x, X, H, h = artist.get_extent()
            raw = np.asarray(artist.get_array())
            if i == 2:
                im = Image.fromarray(raw)
                fmt = "JPEG"
            else:
                im = Image.fromarray(np.round(255 * raw[:, :, 3]).astype("uint8"))
                fmt = "PNG"
            out = io.BytesIO()
            im.save(out, format=fmt, quality=97, subsampling=0)
            items.append(
                [
                    "img",
                    x,
                    h,
                    X - x,
                    H - h,
                    "data:image/"
                    + fmt.lower()
                    + ";base64,"
                    + base64.b64encode(out.getvalue()).decode(),
                ]
            )
        else:
            items.append(
                [
                    "path",
                    encode(artist.get_path(), t),
                    paint(artist.get_facecolor()),
                    paint(artist.get_edgecolor()),
                    round(artist.get_linewidth() / u, 3),
                    artist.get_zorder(),
                ]
            )
    return items


def build(event, edition, heading, message, options):
    ev = event
    lat, lon = ev.latitude, ev.longitude
    place = ev.display_place
    headline = heading or place
    dt = ev.local_dt
    precision = "~" if ev.time_precision == "approximate" else ""
    time = precision + dt.strftime("%H:%M:%S" if dt.second else "%H:%M")
    offset = "UTC" + ev.utc_offset
    coords = f"{abs(lat):.3f}° {'N' if lat >= 0 else 'S'}    {abs(lon):.3f}° {'E' if lon >= 0 else 'W'}"
    stamp = dt.strftime("%d %b %Y").upper()
    msg = message.strip()
    cache = r.cache_dir_from_config({})
    loader = r.Loader(str(cache / "skyfield"))
    eph, _, eph_name = r.choose_ephemeris({}, ev, loader)
    stars, _ = r.safe_star_dataframe(loader)
    obs = (eph["earth"] + wgs84.latlon(lat, lon)).at(
        loader.timescale().from_datetime(ev.utc_dt)
    )

    def project(obj):
        alt, az, _ = obs.observe(obj).apparent().altaz()
        x, y, _ = r.sky_project(alt.degrees, az.degrees)
        return x, -y, alt.degrees

    stars["x"], stars["y"], stars["alt"] = project(Star.from_dataframe(stars))
    sel = stars[(stars.alt >= 0) & (stars.magnitude <= 6.5)].sort_values(
        "magnitude", ascending=False
    )
    xy = sel[["x", "y"]].values
    m = sel.magnitude.values
    planets = {}
    for name, keys in r.PLANET_SPECS.items():
        obj = r.body_from_candidates(eph, keys)
        if obj is not None:
            x, y, a = project(obj)
            if a >= 0:
                planets[name] = np.array([x, y])
    if options.get("moon", True):
        x, y, a = project(eph["moon"])
        if a >= 0:
            planets["Moon"] = np.array([x, y])
    if options.get("sun", False):
        x, y, a = project(eph["sun"])
        if a >= 0:
            planets["Sun"] = np.array([x, y])
    centres = {}

    segments = []
    for const in r.load_constellation_data(cache)[0]["constellations"]:
        points = []
        for line in const.get("lines", []):
            ids = r.hip_ids_from_poly(line)
            points.extend([k for k in ids if k in sel.index])
            for i, j in zip(ids, ids[1:]):
                if (
                    i in stars.index
                    and j in stars.index
                    and min(stars.at[i, "alt"], stars.at[j, "alt"]) >= 0
                ):
                    segments.append(
                        [(stars.at[k, "x"], stars.at[k, "y"]) for k in (i, j)]
                    )
        if len(set(points)) >= 3:
            centres[const["id"][-3:]] = sel.loc[points, ["x", "y"]].values.mean(axis=0)
    f = plt.figure(figsize=(426 / 25.4, 600 / 25.4))
    ax = f.add_axes([0, 0, 1, 1], xlim=(-3, 423), ylim=(597, -3))
    ax.axis("off")

    def width(s, sz, font):
        return (
            TextPath((0, 0), s, size=sz, prop=font_for(font, s)).get_extents().width
            if s.strip()
            else 0
        )

    def txt(x, y, s, sz, col, font="h", align="center", track=0):
        if not s.strip():
            return
        if not track:
            available = (
                2 * min(x, 420 - x) - 14
                if align == "center"
                else (420 - x - 16 if align == "left" else x - 16)
            )
            if y > 430 or y < 55 or sz > 12:
                if align != "center":
                    available = min(available, 180 if sz < 12 else 260)
                sz *= min(1, available / max(0.01, width(s, sz, font)))
        # Text converted to paths for identical cross-platform artwork
        if track:
            widths = [
                TextPath((0, 0), ch, size=sz, prop=font_for(font, ch))
                .get_extents()
                .width
                if ch != " "
                else sz * 0.34
                for ch in s
            ]
            total = sum(widths) + track * (len(s) - 1)
            x -= total * {"center": 0.5, "left": 0, "right": 1}[align]
            for ch, w in zip(s, widths):
                if ch != " ":
                    txt(x, y, ch, sz, col, font, "left")
                x += w + track
            return
        p = TextPath((0, 0), s, size=sz, prop=font_for(font, s))
        q = p.get_extents()
        dx = {"center": (q.x0 + q.x1) * 0.5, "left": q.x0, "right": q.x1}[align]
        ax.add_patch(
            PathPatch(
                p,
                transform=Affine2D().scale(1, -1).translate(x - dx, y) + ax.transData,
                fc=col,
                ec="none",
                zorder=20,
            )
        )

    def circ(x, y, R, c, lw=0.2, fill="none", a=1, z=2):
        o = Circle((x, y), R, edgecolor=c, facecolor=fill, lw=lw * u, alpha=a, zorder=z)
        ax.add_patch(o)
        return o

    def line(x, y, X, Y, c, lw=0.2, a=1, z=8):
        ax.plot([x, X], [y, Y], color=c, lw=lw * u, alpha=a, zorder=z)

    def ticks(x, y, R, c, N=180):
        lines = []
        for i in range(N):
            v = np.array([sin(i * 2 * pi / N), -cos(i * 2 * pi / N)])
            lines.append(
                [
                    [x, y] + v * (R + 1),
                    [x, y]
                    + v
                    * (R + (4 if i % (N // 12) == 0 else 2.6 if i % 5 == 0 else 1.9)),
                ]
            )
        ax.add_collection(
            LineCollection(lines, colors=c, linewidths=0.18 * u, zorder=8)
        )

    def title(s, width, col, font):
        sz = min(
            84,
            width
            / TextPath((0, 0), s, size=1, prop=font_for(font, s)).get_extents().width,
        )
        p = TextPath((0, 0), s, size=sz, prop=font_for(font, s)).get_extents()
        target = {
            "museum": (450, 520),
            "editorial": (18, 115),
            "celestial": (447, 507),
        }[edition]
        sz *= min(1, (target[1] - target[0]) / p.height)
        txt(
            210,
            (target[0] + target[1]) / 2
            + sum(
                TextPath((0, 0), s, size=sz, prop=font_for(font, s))
                .get_extents()
                .intervaly
            )
            / 2,
            s,
            sz,
            col,
            font,
        )

    def graticule(y, R, c, a):
        for j in range(1, 6):
            circ(210, y, R * j / 6, c, 0.19, a=a)
        for j in range(12):
            t = pi * j / 12
            dx = R * sin(t)
            dy = R * cos(t)
            line(210 - dx, y - dy, 210 + dx, y + dy, c, 0.19, a, 3)

    def chart(y, R, k):
        # Reserve bounding boxes in trim coordinates. Try both sides of a
        # marker and omit labels that would cross the horizon or each other.
        boxes = []

        def identify(x, h, name, col, font, sz):
            w = width(name, sz, font)
            for dx in (3, -3 - w):
                for dy in (-2, sz + 3, -8, sz + 9):
                    left, top = x + dx, h + dy - sz
                    right, bottom = left + w, h + dy
                    if any(
                        math.hypot(xx - 210, yy - y) > R - 2
                        for xx in (left, right)
                        for yy in (top, bottom)
                    ):
                        continue
                    if any(
                        left < b + 1
                        and right > a - 1
                        and top < d + 1
                        and bottom > c - 1
                        for a, b, c, d in boxes
                    ):
                        continue
                    boxes.append((left, right, top, bottom))
                    txt(left, bottom, name, sz, col, font, "left")
                    return

        P = np.array([210, y])
        X = P + xy * R
        fg = ["#fff2ca", "#fff9e8", "#fffaea", "#ebfff9"][k]
        lines = ["#e9d5ab", "#fff7ed", "#c6ebff", "#a0dad5"][k]
        if k != 2 and segments and options.get("lines", True):
            ax.add_collection(
                LineCollection(
                    np.array(segments) * R + P,
                    colors=lines,
                    alpha=[0.43, 0.28, 0, 0.65][k],
                    linewidths=0.21 * u,
                    zorder=4,
                )
            )
        b = np.clip((6.6 - m) / 7, 0, 1)
        d = [0.44, 0.49, 0.4, 0.38][k] + [2.8, 4, 2.65, 2.25][k] * b**2.55
        cols = np.tile(to_rgba(fg), (len(m), 1))
        cols[:, 3] = np.minimum(1, [0.57, 0.6, 0.53, 0.55][k] + 1.1 * b)
        if k == 2:
            for sc, alpha in zip(
                [7, 5, 3.8, 2.7, 1.9], [0.018, 0.03, 0.065, 0.11, 0.25]
            ):
                ok = m < 2.8
                ax.scatter(
                    *X[ok].T,
                    s=(d[ok] * u * sc) ** 2,
                    c="#ffe4b5",
                    alpha=alpha,
                    lw=0,
                    zorder=5,
                )
        if k == 0:
            ok = m < 2.5
            ax.scatter(
                *X[ok].T, s=((d[ok] + 0.8) * u) ** 2, c="#12382d", lw=0, zorder=5
            )
        ax.scatter(*X.T, s=(d * u) ** 2, c=cols, lw=0, zorder=7)
        for (x, h), D, mag in zip(X[m < 1.7], d[m < 1.7], m[m < 1.7]):
            if k == 3:
                continue
            if k == 1 or mag < 1.1:
                length = D * [1.35, 2.45, 1.88, 1][k]
                points = []
                for j in range(16):
                    ang = pi * j / 8
                    l = length * (0.115 if j % 2 else 0.43 if j % 4 else 1)
                    points.append([x + l * cos(ang), h + l * sin(ang)])
                ax.add_patch(Polygon(points, fc=fg, ec="none", zorder=9))
        for n, v in planets.items():
            x, h = P + R * v
            co = ["#f3d192", "#fff7e4", "#ffdc99", "#ffb15e"][k]
            circ(x, h, 1.65 if n == "Jupiter" else 1.1, "none", 0, co, z=10)
            if k in (0, 1, 3):
                circ(x, h, 2.6, co, 0.24, z=10)
            if k == 3 and options.get("labels", True):
                identify(x, h, n.upper(), co, "m", 3.7)
        if k == 3 and options.get("labels", True):
            for idx, n in r.BRIGHT_STAR_NAMES.items():
                if idx not in sel.index or sel.at[idx, "magnitude"] > 1.28:
                    continue
                x, h = P + R * sel.loc[idx, ["x", "y"]].values
                identify(x, h, n, fg, "h", 4.25)

    def coordgrid():
        # Fit the equatorial-to-observer rotation to the actual apparent positions.
        a = np.radians(stars.ra_degrees.values)
        d = np.radians(stars.dec_degrees.values)
        eq = np.stack((np.cos(a) * np.cos(d), np.sin(a) * np.cos(d), np.sin(d)), 1)
        alt = np.radians(stars.alt.values)
        az = np.arctan2(stars.y.values, stars.x.values)
        local = np.stack(
            (np.cos(alt) * np.cos(az), np.cos(alt) * np.sin(az), np.sin(alt)), 1
        )
        return np.linalg.lstsq(eq, local, rcond=None)[0]

    def museum():
        ink = "#183a30"
        gold = "#907243"
        cream = "#faf1d9"
        txt(19, 26, "A T L A S   C A E L E S T I S", 6.0, ink, "b", "left")
        txt(19, 38, place, 6.8, ink, "c", "left", 2)
        txt(401, 27, dt.strftime("%d %B %Y"), 9, ink, "i", "right")
        txt(401, 38, time + "  " + offset, 5.3, ink, "b", "right", 0.7)
        y = 245
        R = 172
        circ(210, y, R, ink, 0.4, ink, z=0)
        circ(210, y, R + 17, ink, 0.52)
        circ(210, y, R + 15.4, ink, 0.2)
        circ(210, y, R + 5.5, gold, 0.25)
        ticks(210, y, R, ink, 360)
        graticule(y, R, "#ead5a4", 0.34)
        for j in range(24):
            a = j * pi / 12
            txt(
                210 - (R + 10.5) * sin(a),
                y - (R + 10.5) * cos(a) + 1.55,
                {0: "N", 6: "E", 12: "S", 18: "W"}.get(j, str(15 * j) + "°"),
                5.9 if not j % 6 else 4.8,
                ink,
                "b",
            )
        # Each sprite is a decorative print layer behind the catalogue symbols.
        sheet = Image.open(Path(__file__).with_name("studio") / "atlas.png").convert(
            "L"
        )
        used = []
        for box, key, name, w in [
            ((0, 0, 640, 555), "UMa", "Ursa Major", 88),
            ((640, 0, 1280, 555), "Cyg", "Cygnus", 76),
            ((0, 560, 560, 1280), "Ori", "Orion", 75),
            ((568, 565, 1280, 1280), "Peg", "Pegasus", 103),
        ]:
            if key not in centres or not options.get("engravings", True):
                continue
            centre = centres[key] * R
            centre *= min(1, (R - w * 0.59) / max(1, np.linalg.norm(centre)))
            x = 210 + centre[0]
            h = y + centre[1]
            if any(math.hypot(x - a, h - b) < (w + c) * 0.44 for a, b, c in used):
                continue
            used.append((x, h, w))
            H = w * (box[3] - box[1]) / (box[2] - box[0])
            mask = np.asarray(sheet.crop(box)) / 255
            inkplate = np.empty((*mask.shape, 4))
            inkplate[:, :, :3] = to_rgb("#ffe6ac")
            inkplate[:, :, 3] = np.maximum(0, mask - 0.025) ** 0.84 * 0.9
            ax.imshow(
                inkplate,
                extent=(x - w / 2, x + w / 2, h + H / 2, h - H / 2),
                zorder=3.5,
            )
            if (
                options.get("labels", True)
                and math.hypot(x - 210, h + H * 0.5 + 4 - y) < R - 10
            ):
                txt(x, h + H * 0.5 + 4, name, 5.5, cream, "i")
        chart(y, R, 0)
        title(headline, 289, "#162e24", "d")
        txt(210, 543, msg, 11.2, ink, "c")
        txt(210, 570, coords, 5.7, gold, "b", track=0.92)

    def editorial():
        red = "#ce331e"
        ink = "#24201b"
        title(headline, 379, red, "D")
        txt(
            19,
            119,
            place if headline.casefold() != place.casefold() else "CELESTIAL ATLAS",
            15,
            ink,
            "B",
            "left",
        )
        txt(19, 131, "NIGHT SKY", 5.2, ink, "H", "left", 0.8)
        txt(401, 119, dt.strftime("%d.%m.%Y"), 9.6, ink, "H", "right")
        txt(401, 131, time + "  " + offset, 5.6, ink, "h", "right", 0.45)
        circ(210, 329, 192, red, 0.2, red)
        chart(329, 192, 1)
        line(19, 541, 401, 541, ink, 0.38)
        txt(19, 567, msg, 11.6, ink, "c", "left")
        txt(401, 566, coords, 6.4, red, "H", "right")

    def celestial():
        y = 239
        R = 187
        # Galactic latitude from the ICRS north galactic pole in local sky coordinates.
        a, d = np.deg2rad([192.85948, 27.12825])
        pole = np.array([cos(a) * cos(d), sin(a) * cos(d), sin(d)]) @ coordgrid()
        N = 5050
        tile = np.empty((N, N, 3), np.uint8)
        rng = np.random.default_rng(42)
        noise = np.zeros((N, N), np.float32)
        for size, amp in [
            (13, 0.32),
            (24, 0.27),
            (46, 0.23),
            (96, 0.18),
            (198, 0.14),
            (375, 0.12),
            (800, 0.085),
            (1750, 0.06),
            (3300, 0.05),
        ]:
            noise += (
                np.asarray(
                    Image.fromarray(rng.normal(size=(size, size)).astype("f")).resize(
                        (N, N), Image.Resampling.BICUBIC
                    )
                )
                * amp
            )
        X = np.linspace(-213 / R, 213 / R, N, dtype=np.float32)[None, :]
        for j in range(0, N, 144):
            Y = X.T[j : j + 144]
            rho = np.hypot(X, Y)
            ang = rho * pi / 2
            lat = (pole[0] * X + pole[1] * Y) * np.sin(ang) / np.maximum(
                0.000001, rho
            ) + pole[2] * np.cos(ang)
            v = noise[j : j + 144]
            t = np.abs(lat + 0.055 * v)
            halo = np.exp(-np.abs(1 - rho) * 29)
            rim = np.exp(-np.abs(1 - rho) * 190)
            band = np.exp(-((t / 0.209) ** 2)) * np.exp(0.72 * v)
            core = np.exp(-((t / 0.077) ** 2)) * np.exp(1.14 * v)
            dusk = (0.48 + 0.42 * Y - 0.26 * X + 0.12 * v) * np.exp(
                -(((rho - 0.74) / 0.61) ** 2)
            )
            for i in range(3):
                val = (
                    [6, 19, 38][i]
                    + halo * [10, 36, 54][i]
                    + rim * [55, 110, 126][i]
                    + (rho <= 1)
                    * (
                        [5, 13, 31][i]
                        + dusk * [22, 46, 71][i]
                        + band * [32, 36, 42][i]
                        + core * [65, 50, 37][i]
                    )
                )
                tile[j : j + 144, :, i] = np.clip(
                    val + rng.normal(0, 0.87, size=val.shape), 0, 255
                )
        ax.imshow(
            tile, extent=(-3, 423, y + 213, y - 213), interpolation="none", zorder=0
        )
        chart(y, R, 2)
        circ(210, y, R, "#b4e3ff", 0.27, a=0.76)
        gold = "#f6d7a1"
        txt(210, 33, place.upper(), 8.5, gold, "b")
        title(heading or "Under One Sky", 343, gold, "d")
        txt(210, 533, msg, 10.7, "#ffefd9", "c")
        txt(210, 567, stamp + "   ·   " + time + "   " + offset, 7, gold, "b")

    def archive():
        fg = "#e0f4e7"
        a = "#ffb360"
        g = "#7fc3bc"
        txt(20, 32, headline.upper(), 17, fg, "b", "left")
        txt(
            21,
            48,
            place
            if heading and heading.casefold() != place.casefold()
            else "STAR ATLAS",
            7.2,
            fg,
            "c",
            "left",
        )
        txt(400, 29, dt.strftime("%Y.%m.%d"), 8, a, "m", "right")
        txt(400, 46, time + "  " + offset, 6, fg, "m", "right")
        y = 253
        R = 172
        graticule(y, R, g, 0.45)
        ticks(210, y, R, g, 360)
        circ(210, y, R, g, 0.38)
        circ(210, y, R + 5, g, 0.22)
        for j in range(24):
            t = j * pi / 12
            txt(
                210 - 187 * sin(t),
                y - 187 * cos(t) + 2,
                {0: "N", 6: "E", 12: "S", 18: "W"}.get(j, str(j * 15) + "°"),
                7 if not j % 6 else 4.9,
                a if not j % 6 else g,
                "m",
            )
        from skyfield.framelib import ecliptic_frame

        lam = np.linspace(0, 2 * pi, 5000)
        xyz = ecliptic_frame.rotation_at(obs.t).T @ np.array(
            [np.cos(lam), np.sin(lam), 0 * lam]
        )
        ra = np.arctan2(xyz[1], xyz[0]) * 12 / pi
        dec = np.arcsin(xyz[2]) * 180 / pi
        x, h, alt = project(Star(ra_hours=ra, dec_degrees=dec))
        ax.plot(
            210 + R * x,
            np.where(alt >= 0, y + R * h, np.nan),
            lw=0.53 * u,
            c=a,
            zorder=5,
        )
        chart(y, R, 3)
        line(20, 462, 400, 462, g, 0.32)
        for x, k, v in [
            (20, "LATITUDE", f"{abs(lat):.3f}° " + ("N" if lat >= 0 else "S")),
            (151, "LONGITUDE", f"{abs(lon):.3f}° " + ("E" if lon >= 0 else "W")),
            (289, "STARS  ≤  6.5 MAG", f"{len(sel):,}"),
        ]:
            txt(x, 478, k, 5, g, "m", "left", 0.36)
            txt(x, 496, v, 10.2, fg, "m", "left")
        line(20, 509, 400, 509, g, 0.26)
        line(20, 525, 38, 525, a, 0.64)
        txt(43, 527, "ECLIPTIC", 5.5, a, "m", "left")
        txt(
            400,
            527,
            "HIPPARCOS   /   " + eph_name.upper().split(".")[0],
            5.5,
            g,
            "m",
            "right",
        )
        txt(210, 566, msg, 10.5, fg, "c")

    try:
        fn = (museum, editorial, celestial, archive)
        k = ("museum", "editorial", "celestial", "archive").index(edition)
        fn[k]()
        return dict(
            items=layers_for(ax, k),
            stars=len(sel),
            utc=ev.utc_dt.isoformat(),
            bodies=list(planets),
        )
    finally:
        plt.close(f)
