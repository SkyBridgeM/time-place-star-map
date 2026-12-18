"""Dynamic studio artwork in millimetres, rendered into portable drawing layers."""

import base64
import io
import math
from datetime import datetime
from functools import lru_cache
from itertools import groupby, pairwise
from math import cos, pi, sin
from pathlib import Path
from typing import NamedTuple

# Matplotlib 3.11 eagerly imports its TeX reader even for Agg. Defer the
# reader in minimal installations: all our lettering uses FreeType paths.
import importlib.util
import sys

import matplotlib

if "matplotlib.dviread" not in sys.modules and importlib.util.find_spec("fontTools") is None:
    spec = importlib.util.find_spec("matplotlib.dviread")
    spec.loader = importlib.util.LazyLoader(spec.loader)
    reader = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = reader
    matplotlib.dviread = reader
    spec.loader.exec_module(reader)

from matplotlib.figure import Figure
import numpy as np
from matplotlib import font_manager
from matplotlib.collections import LineCollection, PathCollection
from matplotlib.colors import to_hex, to_rgb, to_rgba
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, PathPatch, Polygon
from matplotlib.path import Path as MPath
from matplotlib.textpath import TextPath, TextToPath
from matplotlib.transforms import Affine2D
from PIL import Image
from skyfield.api import Star, wgs84

from . import astronomy as r
from . import fonts as font_pack
from . import reading
from .language import NAMES, choose, date_label, direction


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


TYPE = {
    "museum": {"title": "book", "place": "song", "message": "song"},
    "editorial": {"title": "poster", "place": "medium", "message": "sans"},
    "celestial": {"title": "kai", "place": "light", "message": "light"},
    "archive": {"title": "medium", "place": "sans", "message": "thin"},
}
SONG = (
    "Songti SC",
    "Source Han Serif SC",
    "Noto Serif CJK SC",
    "Noto Serif SC",
    "SimSun",
)
SANS = (
    "PingFang SC",
    "Microsoft YaHei",
    "Source Han Sans SC",
    "Noto Sans CJK SC",
    "Noto Sans SC",
    "SimHei",
)
FACES = {
    "book": (SONG + SANS, 700),
    "song": (SONG + SANS, 400),
    "light": (SONG + SANS, 300),
    "poster": (SONG + SANS, 900),
    "kai": (("Kaiti SC", "KaiTi", "STKaiti") + SONG + SANS, 400),
    "wenkai": (("LXGW WenKai", "Kaiti SC", "KaiTi") + SONG + SANS, 400),
    "medium": (SANS + SONG, 600),
    "sans": (SANS + SONG, 400),
    "thin": (SANS + SONG, 300),
}


@lru_cache(maxsize=32)
def faces(style):
    cached = tuple(
        FontProperties(fname=str(path))
        for path in font_pack.cached_cjk_paths(style)
    )
    families, weight = FACES[style]
    available = font_manager.fontManager.get_font_names()
    system = tuple(
        FontProperties(family=[name], weight=weight)
        for name in families
        if name in available
    )
    return cached + system


@lru_cache(maxsize=1)
def font_files():
    files = {}
    for key in ("b", "i", "d", "D", "h", "H", "m"):
        bundled = font_pack.bundled_latin_path(key)
        if bundled is not None:
            files[key] = FontProperties(fname=str(bundled))
    for key, family, index in [
        ("b", "Baskerville", 0),
        ("i", "Baskerville", 2),
        ("d", "Didot", 0),
        ("D", "Didot", 2),
        ("h", "HelveticaNeue", 0),
        ("H", "HelveticaNeue", 1),
        ("c", "Songti", 6),
        ("B", "Songti", 0),
    ]:
        if key in files:
            continue
        if key in ("c", "B"):
            cjk = font_pack.cached_cjk_paths("song" if key == "c" else "book")
            if cjk:
                files[key] = FontProperties(fname=str(cjk[0]))
                continue
        for root in (
            Path("/System/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental"),
        ):
            path = root / (family + ".ttc")
            if path.exists():
                try:
                    face = font_manager.FontPath(str(path), index)
                    font_manager.get_font(face)
                    files[key] = FontProperties(fname=face)
                    break
                except (OSError, RuntimeError, ValueError):
                    continue
        else:
            files[key] = FontProperties(
                family="DejaVu Sans" if key in "hH" else "DejaVu Serif",
                weight="bold" if key.isupper() else "normal",
                style="italic" if key == "i" else "normal",
            )
    if "m" not in files:
        files["m"] = FontProperties(family="DejaVu Sans Mono")
    return files


_font_revision = None


def sync_font_caches() -> None:
    """Called under the render lock before using cached glyphs and outlines."""
    global _font_revision
    revision = font_pack.font_revision()
    if revision != _font_revision:
        clear_font_caches()
        _font_revision = revision


def clear_font_caches() -> None:
    font_files.cache_clear()
    faces.cache_clear()
    font_for.cache_clear()
    outline.cache_clear()
    text_bounds.cache_clear()


def supports(prop, ch):
    try:
        face = font_manager.get_font(font_manager.findfont(prop))
        if "lastresort" in face.family_name.lower().replace(" ", ""):
            return False
        if not face.get_char_index(ord(ch)):
            return False
        if not ch.isspace():
            face.load_char(ord(ch))
            return bool(len(face.get_path()[0]))
        return True
    except (OSError, RuntimeError, ValueError):
        return False


@lru_cache(maxsize=4096)
def font_for(key, ch):
    latin, style = key if isinstance(key, tuple) else (key, "song")
    primary = font_files()[latin]
    cjk = (
        r.contains_cjk(ch)
        or ch in "“”‘’—…"
        or 0x3000 <= ord(ch) <= 0x303F
        or ord(ch) >= 0xFF00
    )
    candidates = (*faces(style), primary) if cjk else (primary, *faces(style))
    for prop in candidates:
        if supports(prop, ch):
            return prop
    # Check the actual collection face, not the union of a TTC's cmaps.
    for entry in font_manager.fontManager.ttflist:
        prop = FontProperties(fname=font_manager.FontPath(entry.fname, entry.index))
        if supports(prop, ch):
            return prop
    raise r.FontCoverageError(
        f"缺少字形 {ch} (U+{ord(ch):04X})，请安装支持该字符的字体或换字。"
    )


@lru_cache(maxsize=128)
def outline(text, font):
    paths = []
    x = 0
    metrics = TextToPath()
    for prop, chars in groupby(text, lambda ch: font_for(font, ch)):
        run = "".join(chars)
        if run.strip():
            paths.append(TextPath((x, 0), run, size=1, prop=prop))
        x += (
            metrics.get_text_width_height_descent(run, prop, False)[0]
            / prop.get_size_in_points()
        )
    return MPath.make_compound_path(*paths)


u = 72 / 25.4


@lru_cache(maxsize=256)
def text_bounds(text, font):
    return outline(text, font).get_extents()


def tracked_widths(text, font, size):
    return [
        size
        * (
            text_bounds(ch, font).width
            if not ch.isspace()
            else (1 if ch == "　" else 0.34)
        )
        for ch in text
    ]


def balanced_lines(text, font, count):
    """Balance by glyph advance, preferring nearby word and punctuation breaks."""

    metrics = TextToPath()
    advances = {
        ch: metrics.get_text_width_height_descent(ch, font_for(font, ch), False)[0]
        for ch in set(text)
    }
    positions = np.cumsum([0] + [advances[ch] for ch in text])
    start = 0
    lines = []
    for remaining in range(count, 1, -1):
        target = (positions[-1] - positions[start]) / remaining

        def cost(i, start=start, target=target):
            distance = abs(positions[i] - positions[start] - target)
            if text[i] in "。，、；：！？）】”.,!?;:" or text[i - 1] in "（【“":
                return distance + target
            if text[i - 1 : i + 1].isascii() and text[i - 1 : i + 1].isalnum():
                return distance + target * 0.2
            return distance

        end = min(range(start + 1, len(text) - remaining + 2), key=cost)
        lines.append(text[start:end])
        start = end
    return [*lines, text[start:]]


def fit_lettering(text, font, preferred, width, rows=1, track=0, box=None):
    # A2 design units. Final 8 pt check uses the actual trim scale, excluding bleed.
    manual = text.split("\n") if "\n" in text else None
    if manual and len(manual) > 3:
        raise ValueError("寄语最多 3 行，请减少换行。")
    if track and not manual:
        ink = sum(tracked_widths(text, font, preferred))
        gap = max(0, min(track, (width - ink) / max(1, len(text) - 1)))
        if gap:
            return [text], preferred, gap
    best = None
    counts = (len(manual),) if manual else range(1, min(rows, len(text)) + 1)
    for count in counts:
        lines = manual or ([text] if count == 1 else balanced_lines(text, font, count))
        if not manual and any(not line.strip() for line in lines):
            continue
        # Empty manual lines reserve a baseline but have no ink bounds.
        bounds = [text_bounds(line, font) for line in lines if line.strip()]
        widest = max((b.width for b in bounds), default=0)
        size = min(preferred, width / max(0.01, widest))
        if box or count > 1:
            height = box[1] - box[0] if box else 32
            tallest = max((b.height for b in bounds), default=0)
            size = min(size, height / (tallest + 1.3 * (count - 1)))
        if best is None or size > best[1]:
            best = (lines, size, 0)
        if size >= min(preferred, 8.5):
            break
    return best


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


class Observation(NamedTuple):
    utc_dt: datetime
    latitude: float
    longitude: float
    timezone: str
    fold: int
    cache: Path
    revision: tuple


def sky_for(ev):
    cache = r.cache_dir_from_config({})
    name = r.ephemeris_name(ev.utc_dt.year)
    files = (
        cache / "skyfield" / name,
        cache / "skyfield/hip_main.dat",
        cache / "stellarium" / f"western-{r.STELLARIUM_COMMIT}.json",
    )
    # Check after first download too, so the very next layout hits the cache.
    if not all(path.exists() for path in files):
        loader = r.Loader(str(cache / "skyfield"))
        r.choose_ephemeris({}, ev, loader)
        if not files[1].exists():
            r.ensure_hipparcos(loader)
        r.load_constellation_data(cache)
    revision = tuple(
        (st.st_size, st.st_mtime_ns, st.st_ino) for st in map(Path.stat, files)
    )
    return projected_sky(
        Observation(
            ev.utc_dt,
            ev.latitude,
            ev.longitude,
            ev.timezone_name,
            ev.fold,
            cache,
            revision,
        )
    )


@lru_cache(maxsize=8)
def projected_sky(ev):
    """Only retain visible stars and small projected arrays, never the observer or artwork."""
    lat, lon, cache = ev.latitude, ev.longitude, ev.cache
    loader = r.Loader(str(cache / "skyfield"))
    eph, _, eph_name = r.choose_ephemeris({}, ev, loader)
    stars = r.load_stars(loader)
    observer = eph["earth"] + wgs84.latlon(lat, lon)
    obs = observer.at(loader.timescale().from_datetime(ev.utc_dt))
    sky = reading.observe(ev, eph, observer, obs)

    def project(obj):
        alt, az, _ = obs.observe(obj).apparent().altaz()
        x, y, _ = r.sky_project(alt.degrees, az.degrees)
        return x, -y, alt.degrees, az.degrees

    # Match Skyfield Star.from_dataframe at the Hipparcos J1991.25 epoch.
    x, y, alt, az = project(Star(
        ra_hours=stars.ra_degrees / 15.0, dec_degrees=stars.dec_degrees,
        ra_mas_per_year=stars.ra_mas_per_year, dec_mas_per_year=stars.dec_mas_per_year,
        parallax_mas=stars.parallax_mas, epoch=1721045.0 + 1991.25 * 365.25,
    ))
    # Reverse both input and output to preserve the previous quicksort tie order.
    visible = np.flatnonzero((alt >= 0) & (stars.magnitude <= 6.5))[::-1]
    visible = visible[np.argsort(stars.magnitude[visible])][::-1]
    sel = np.rec.fromarrays(
        [v[visible] for v in (stars.hip, x, y, stars.magnitude, alt, az)],
        names="hip,x,y,magnitude,alt,az",
    )
    index = {int(hip): i for i, hip in enumerate(stars.hip)}
    selected = set(sel.hip)
    planets = {}
    for name, keys in r.PLANET_SPECS.items():
        obj = r.body_from_candidates(eph, keys)
        if obj is not None:
            _, _, body_alt, body_az = project(obj)
            sky["positions"][name] = (float(body_alt), float(body_az))
    for name, (body_alt, body_az) in sky["positions"].items():
        if body_alt >= 0:
            px, py, _ = r.sky_project(body_alt, body_az)
            planets[name] = np.array([px, -py])
    centres = {}

    segments = []
    for const in r.load_constellation_data(cache)[0]["constellations"]:
        points = []
        for line in const.get("lines", []):
            ids = r.hip_ids_from_poly(line)
            points.extend(index[k] for k in ids if k in selected)
            for i, j in pairwise(ids):
                if i in index and j in index:
                    pair = index[i], index[j]
                    if min(alt[pair[0]], alt[pair[1]]) >= 0:
                        segments.append([(x[k], y[k]) for k in pair])
        if len(set(points)) >= 3:
            centres[const["id"][-3:]] = np.array([x[points], y[points]]).mean(axis=1)

    def coordgrid():
        # Fit the equatorial-to-observer rotation to the actual apparent positions.
        a = np.radians(stars.ra_degrees)
        d = np.radians(stars.dec_degrees)
        eq = np.stack((np.cos(a) * np.cos(d), np.sin(a) * np.cos(d), np.sin(d)), 1)
        altitude = np.radians(alt)
        angle = np.arctan2(y, x)
        local = np.stack(
            (np.cos(altitude) * np.cos(angle), np.cos(altitude) * np.sin(angle), np.sin(altitude)), 1
        )
        return np.linalg.lstsq(eq, local, rcond=None)[0]

    from skyfield.framelib import ecliptic_frame

    lam = np.linspace(0, 2 * pi, 5000)
    xyz = ecliptic_frame.rotation_at(obs.t).T @ np.array(
        [np.cos(lam), np.sin(lam), 0 * lam]
    )
    ra = np.arctan2(xyz[1], xyz[0]) * 12 / pi
    dec = np.arcsin(xyz[2]) * 180 / pi
    rotation = coordgrid()
    x, h, alt, _ = project(Star(ra_hours=ra, dec_degrees=dec))
    return (
        sel,
        planets,
        sky,
        segments,
        centres,
        rotation,
        (x, h, alt),
        eph_name,
    )


def positioned_text(x, s, sz, font, align, track):
    if not s.strip():
        return
    # Text converted to paths for identical cross-platform artwork
    if track:
        widths = tracked_widths(s, font, sz)
        total = sum(widths) + track * (len(s) - 1)
        x -= total * {"center": 0.5, "left": 0, "right": 1}[align]
        for ch, w in zip(s, widths):
            if not ch.isspace():
                yield from positioned_text(x, ch, sz, font, "left", 0)
            x += w + track
        return
    p = outline(s, font).transformed(Affine2D().scale(sz))
    q = p.get_extents()
    dx = {"center": (q.x0 + q.x1) * 0.5, "left": q.x0, "right": q.x1}[align]
    yield p, x - dx


def lettering_layers(ev, edition, heading, message, lang="classic", font_style="default"):
    place = ev.display_place
    headline = heading or place
    msg = message if "\n" in message else message.strip()
    items = []

    def txt(x, y, s, sz, col, font="h", align="center", track=0):
        for p, dx in positioned_text(x, s, sz, font, align, track):
            transform = Affine2D().scale(1, -1).translate(dx, y)
            items.append(["path", encode(p, transform), [col, 1], None, 0, 20])

    print_sizes = {}

    def lettering(
        field,
        x,
        y,
        s,
        sz,
        col,
        font,
        limit,
        align="center",
        track=0,
        rows=1,
        box=None,
        role=None,
    ):
        if not s.strip():
            return
        role = role or ("message" if field == "寄语" else "place")
        font = font_pack.role_override(font_style, edition, role, font, TYPE[edition][role])
        lines, size, spacing = fit_lettering(s, font, sz, limit, rows, track, box)
        print_sizes[field] = min(print_sizes.get(field, size), size)
        if box or len(lines) > 1:
            middle = sum(box) / 2 if box else y - sz * 0.34
            y = middle - (len(lines) - 1) * size * 0.65
        for line in lines:
            if not line.strip():
                y += size * 1.3
                continue
            baseline = y
            if box or len(lines) > 1:
                bounds = text_bounds(line, font)
                baseline += size * sum(bounds.intervaly) / 2
            txt(x, baseline, line, size, col, font, align, spacing)
            y += size * 1.3

    def title(s, width, col, font):
        box = {
            "museum": (450, 520),
            "editorial": (18, 103),
            "celestial": (447, 507),
        }[edition]
        lettering(
            "标题" if heading else "印刷地名",
            210,
            0,
            s,
            84,
            col,
            font,
            width,
            rows=3,
            box=box,
            role="title",
        )

    if edition == "museum":
        ink = "#183a30"
        lettering("印刷地名", 19, 38, place, 6.8, ink, "c", 280, "left", 2)
        title(headline, 289, "#162e24", "d")
        lettering("寄语", 210, 543, msg, 11.2, ink, "c", 380, rows=3)
    if edition == "editorial":
        red, ink = "#ce331e", "#24201b"
        title(headline, 379, red, "D")
        lettering(
            "印刷地名",
            19,
            119,
            place
            if headline.casefold() != place.casefold()
            else choose(lang, "天文星图", "CELESTIAL ATLAS"),
            15,
            ink,
            "B",
            280,
            "left",
        )
        lettering("寄语", 19, 567, msg, 11.6, ink, "c", 284, "left", rows=3)
    if edition == "celestial":
        gold = "#f6d7a1"
        lettering(
            "印刷地名",
            210,
            33,
            place.upper() if lang == "classic" else place,
            8.5,
            gold,
            "b",
            380,
        )
        title(heading or choose(lang, "同一片星空", "Under One Sky"), 343, gold, "d")
        lettering("寄语", 210, 533, msg, 10.7, "#ffefd9", "c", 380, rows=3)
    if edition == "archive":
        fg = "#e0f4e7"
        lettering(
            "标题" if heading else "印刷地名",
            20,
            32,
            headline.upper() if lang == "classic" else headline,
            17,
            fg,
            "b",
            280,
            "left",
            role="title",
        )
        lettering(
            "印刷地名",
            21,
            48,
            place
            if heading and heading.casefold() != place.casefold()
            else choose(lang, "星图", "STAR ATLAS"),
            7.2,
            fg,
            "c",
            280,
            "left",
        )
        lettering("寄语", 210, 566, msg, 10.5, fg, "c", 380, rows=3)
    return {
        "items": items,
        "min_scale": {field: 8 / (size * u) for field, size in print_sizes.items()},
    }


def plate_layout(centre, box, w, caption_w, reserved, markers, y, R):
    """Fit a Museum motif and its optional caption inside the horizon."""
    for factor in (1, 0.84, 0.68):
        W = w * factor
        H = W * (box[3] - box[1]) / (box[2] - box[0])
        half = max(W, caption_w) / 2
        extra = 8 if caption_w else 0
        for inset in (0, 8, 16):
            x, h = [210, y] + centre * max(
                0, 1 - inset / max(1, np.linalg.norm(centre))
            )
            rect = (x - half, x + half, h - H / 2, h + H / 2 + extra)
            l, rgt, t, b = rect
            if math.hypot(abs(x - 210) + half, max(abs(t - y), abs(b - y))) > R - 2:
                continue
            if any(
                l < B + 2 and rgt > A - 2 and t < D + 2 and b > C - 2
                for A, B, C, D in reserved
            ):
                continue
            if caption_w and any(
                abs(x - X) < caption_w / 2 + pad and abs(b - 4 - Y) < pad + 4
                for X, Y, pad in markers
            ):
                continue
            return x, h, W, H, rect
    return None


CELESTIAL_QUALITY = {
    "thumb": (640, 86, 2),
    "preview": (1200, 92, 0),
    "print": (5050, 97, 0),
}


def _celestial_pole(rotation) -> tuple[float, float, float]:
    # Galactic latitude from the ICRS north galactic pole in local sky coordinates.
    a, d = np.deg2rad([192.85948, 27.12825])
    pole = np.array([cos(a) * cos(d), sin(a) * cos(d), sin(d)]) @ rotation
    return tuple(round(float(v), 9) for v in pole)


def _celestial_tile(pole_key: tuple[float, float, float], N: int) -> np.ndarray:
    R = np.float32(187.0)
    pole = np.array(pole_key, dtype=np.float32)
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
        # Scale noise octaves cleanly without upsampling octaves finer than N.
        octave = min(size, N)
        sample = np.empty((octave, octave), dtype=np.float32)
        for y0 in range(0, octave, 256):
            y1 = min(y0 + 256, octave)
            sample[y0:y1] = rng.normal(size=(y1 - y0, octave))
        amp32 = np.float32(amp)
        if octave != N:
            src = Image.frombuffer("F", (octave, octave), sample, "raw", "F", 0, 1)
            scale = octave / N
            for y0 in range(0, N, 256):
                y1 = min(y0 + 256, N)
                strip = src.resize(
                    (N, y1 - y0),
                    Image.Resampling.BICUBIC,
                    box=(0.0, y0 * scale, float(octave), y1 * scale),
                )
                buf = np.frombuffer(strip.tobytes(), dtype=np.float32).reshape(
                    y1 - y0, N
                )
                strip.close()
                noise[y0:y1] += buf * amp32
            src.close()
            del src, sample
        else:
            noise += sample * amp32
            del sample
    tile = np.empty((N, N, 3), np.uint8)
    X = np.linspace(np.float32(-213.0) / R, np.float32(213.0) / R, N, dtype=np.float32)[
        None, :
    ]
    half_pi = np.float32(pi / 2)
    eps = np.float32(1e-6)
    base_rgb = (np.float32(6), np.float32(19), np.float32(38))
    halo_rgb = (np.float32(10), np.float32(36), np.float32(54))
    rim_rgb = (np.float32(55), np.float32(110), np.float32(126))
    sky_rgb = (np.float32(5), np.float32(13), np.float32(31))
    dusk_rgb = (np.float32(22), np.float32(46), np.float32(71))
    band_rgb = (np.float32(32), np.float32(36), np.float32(42))
    core_rgb = (np.float32(65), np.float32(50), np.float32(37))
    for j in range(0, N, 144):
        Y = X.T[j : j + 144]
        rho = np.hypot(X, Y)
        ang = rho * half_pi
        lat = (pole[0] * X + pole[1] * Y) * np.sin(ang) / np.maximum(
            eps, rho
        ) + pole[2] * np.cos(ang)
        v = noise[j : j + 144]
        t = np.abs(lat + np.float32(0.055) * v)
        halo = np.exp(-np.abs(np.float32(1.0) - rho) * np.float32(29.0))
        rim = np.exp(-np.abs(np.float32(1.0) - rho) * np.float32(190.0))
        band = np.exp(-((t / np.float32(0.209)) ** 2)) * np.exp(np.float32(0.72) * v)
        core = np.exp(-((t / np.float32(0.077)) ** 2)) * np.exp(np.float32(1.14) * v)
        dusk = (
            np.float32(0.48)
            + np.float32(0.42) * Y
            - np.float32(0.26) * X
            + np.float32(0.12) * v
        ) * np.exp(-(((rho - np.float32(0.74)) / np.float32(0.61)) ** 2))
        inside = (rho <= np.float32(1.0)).astype(np.float32)
        for i in range(3):
            val = (
                base_rgb[i]
                + halo * halo_rgb[i]
                + rim * rim_rgb[i]
                + inside
                * (
                    sky_rgb[i]
                    + dusk * dusk_rgb[i]
                    + band * band_rgb[i]
                    + core * core_rgb[i]
                )
            )
            grain = rng.normal(0.0, 0.87, size=val.shape).astype(np.float32)
            tile[j : j + 144, :, i] = np.clip(val + grain, 0, 255)
    del noise
    return tile


def _encode_celestial_jpeg(pole_key: tuple[float, float, float], quality: str) -> bytes:
    size, jpeg_quality, subsampling = CELESTIAL_QUALITY[quality]
    tile = _celestial_tile(pole_key, size)
    out = io.BytesIO()
    im = Image.frombuffer("RGB", (size, size), tile, "raw", "RGB", 0, 1)
    try:
        im.save(out, format="JPEG", quality=jpeg_quality, subsampling=subsampling)
    finally:
        im.close()
        del tile
    return out.getvalue()


@lru_cache(maxsize=16)
def _celestial_preview_jpeg(pole_key: tuple[float, float, float], quality: str) -> bytes:
    return _encode_celestial_jpeg(pole_key, quality)


@lru_cache(maxsize=3)
def _celestial_print_jpeg(pole_key: tuple[float, float, float]) -> bytes:
    return _encode_celestial_jpeg(pole_key, "print")


def celestial_texture_jpeg(
    pole_key: tuple[float, float, float], quality: str = "print"
) -> bytes:
    """Return cached JPEG bytes for the procedural Milky Way with isolated print cache."""
    if quality not in CELESTIAL_QUALITY:
        raise ValueError(f"Unknown celestial quality tier: {quality!r}")
    if quality == "print":
        return _celestial_print_jpeg(pole_key)
    return _celestial_preview_jpeg(pole_key, quality)


def clear_texture_cache() -> None:
    _celestial_preview_jpeg.cache_clear()
    _celestial_print_jpeg.cache_clear()


def build(event, edition, heading, message, options, *, quality="print", inline_images=True):
    lang = options.get("language", "classic")
    font_style = options.get("font_style", "default")

    def label(zh, en, classic=None):
        return choose(lang, zh, en, classic)

    def compass(key):
        return direction(lang, key)

    ev = event
    lat, lon = ev.latitude, ev.longitude
    dt = ev.local_dt
    precision = "~" if ev.time_precision == "approximate" else ""
    time = precision + dt.strftime("%H:%M:%S" if dt.second else "%H:%M")
    offset = "UTC" + ev.utc_offset
    coords = f"{abs(lat):.3f}° {compass('N' if lat >= 0 else 'S')}    {abs(lon):.3f}° {compass('E' if lon >= 0 else 'W')}"
    stamp = date_label(dt, lang, dt.strftime("%d %b %Y").upper())
    sel, bodies, sky, segments, centres, rotation, ecliptic, eph_name = sky_for(ev)
    xy = np.column_stack((sel.x, sel.y))
    m = sel.magnitude
    daylight = sky["light"] == "白昼"
    used = []
    plates = []
    planets = bodies.copy()
    if not options.get("moon", True):
        planets.pop("Moon", None)
    if not options.get("sun", False):
        planets.pop("Sun", None)
    words = lettering_layers(ev, edition, heading, message, lang, font_style)
    f = Figure(figsize=(426 / 25.4, 600 / 25.4))
    ax = f.add_axes([0, 0, 1, 1], xlim=(-3, 423), ylim=(597, -3))
    ax.axis("off")

    def width(s, sz, font):
        return (
            outline(s, font).transformed(Affine2D().scale(sz)).get_extents().width
            if s.strip()
            else 0
        )

    def txt(x, y, s, sz, col, font="h", align="center", track=0):
        for p, dx in positioned_text(x, s, sz, font, align, track):
            ax.add_patch(
                PathPatch(
                    p,
                    transform=Affine2D().scale(1, -1).translate(dx, y) + ax.transData,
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
            if n == "Moon":
                radius = 4.8
                circ(x, h, radius, fg, 0.28, "#132334", z=11)
                points = reading.lunar_shape(sky["fraction"], sky["angle"])
                ax.add_patch(
                    Polygon(points * radius + [x, h], fc=fg, ec="none", zorder=12)
                )
                boxes.append((x - 5, x + 5, h - 5, h + 5))
            elif n == "Sun":
                circ(x, h, 2.4, "none", 0, co, z=10)
                for t in np.arange(12) * pi / 6:
                    line(
                        x + 3 * cos(t),
                        h + 3 * sin(t),
                        x + 4 * cos(t),
                        h + 4 * sin(t),
                        co,
                        0.36,
                        z=10,
                    )
                boxes.append((x - 4, x + 4, h - 4, h + 4))
            else:
                circ(x, h, 1.65 if n == "Jupiter" else 1.1, "none", 0, co, z=10)
                if k in (0, 1, 3):
                    circ(x, h, 2.6, co, 0.24, z=10)
            if k == 3 and options.get("labels", True):
                identify(x, h, label(NAMES[n], n.upper()), co, "m", 3.7)
        if k == 3 and options.get("labels", True):
            for idx, n in r.BRIGHT_STAR_NAMES.items():
                match = np.flatnonzero(sel.hip == idx)
                if not match.size or m[match[0]] > 1.28:
                    continue
                x, h = P + R * xy[match[0]]
                identify(x, h, label(NAMES[n], n), fg, "h", 4.25)

    def museum():
        ink = "#183a30"
        gold = "#907243"
        cream = "#faf1d9"
        txt(
            19,
            26,
            label("天文星图", "CELESTIAL ATLAS", "A T L A S   C A E L E S T I S"),
            6.0,
            ink,
            "b",
            "left",
        )
        txt(
            401,
            27,
            date_label(dt, lang, dt.strftime("%d %B %Y"), True),
            8 if lang == "both" else 9,
            ink,
            "i",
            "right",
        )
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
                compass("NESW"[j // 6]) if j % 6 == 0 else str(15 * j) + "°",
                (4.3 if lang == "both" else 5.9) if not j % 6 else 4.8,
                ink,
                "b",
            )
        # Each sprite is a decorative print layer behind the catalogue symbols.
        expanded = options.get("expanded", lang != "classic")
        motifs = [
            ((0, 0, 640, 555), "UMa", "Ursa Major", 88),
            ((640, 0, 1280, 555), "Cyg", "Cygnus", 76),
            ((0, 560, 560, 1280), "Ori", "Orion", 75),
            ((568, 565, 1280, 1280), "Peg", "Pegasus", 103),
        ]
        if expanded:
            motifs.extend(
                [
                    ((8, 48, 405, 350), "Leo", "Leo", 78),
                    ((485, 40, 765, 384), "Lyr", "Lyra", 44),
                    ((837, 64, 1250, 340), "Tau", "Taurus", 70),
                    ((15, 435, 395, 799), "Sco", "Scorpius", 75),
                    ((433, 438, 815, 789), "Car", "Carina", 70),
                    ((846, 431, 1246, 790), "Pav", "Pavo", 65),
                    ((13, 833, 407, 1225), "Phe", "Phoenix", 62),
                    ((420, 884, 834, 1170), "Dor", "Dorado", 58),
                    ((848, 834, 1232, 1214), "Aql", "Aquila", 58),
                ]
            )
        modern = expanded or lang != "classic"
        sheets = {}
        reserved = []
        markers = [
            (*([210, y] + v * R), 6 if n == "Moon" else 4) for n, v in planets.items()
        ]
        markers += [(*point, 3) for point in ([210, y] + xy[m < 1.5] * R)]
        for i, (box, key, name, w) in enumerate(motifs):
            if key not in centres or not options.get("engravings", True):
                continue
            centre = centres[key] * R
            if modern:
                # Keep the image tied to the visible asterism, shrinking near
                # the rim. Reserve the full rectangle including its caption.
                caption = (
                    label(NAMES[name], name) if options.get("labels", True) else ""
                )
                caption_w = width(caption, 5.5, "i")
                layout = plate_layout(
                    centre, box, w, caption_w, reserved, markers, y, R
                )
                if layout is None:
                    continue
                x, h, w, H, rect = layout
                reserved.append(rect)
            else:
                centre *= min(1, (R - w * 0.59) / max(1, np.linalg.norm(centre)))
                x, h = [210, y] + centre
                if any(math.hypot(x - a, h - b) < (w + c) * 0.44 for a, b, c in used):
                    continue
                H = w * (box[3] - box[1]) / (box[2] - box[0])
                caption = (
                    name
                    if options.get("labels", True)
                    and math.hypot(x - 210, h + H * 0.5 + 4 - y) < R - 10
                    else ""
                )
            used.append((x, h, w))
            plates.append(
                {"key": key, "caption": caption, "rect": rect if modern else None}
            )
            file = "atlas.png" if i < 4 else "seasons.png"
            if file not in sheets:
                sheets[file] = Image.open(
                    Path(__file__).with_name("studio") / file
                ).convert("L")
            mask = np.asarray(sheets[file].crop(box)) / 255
            inkplate = np.empty((*mask.shape, 4))
            inkplate[:, :, :3] = to_rgb("#ffe6ac")
            inkplate[:, :, 3] = np.maximum(0, mask - 0.025) ** 0.84 * 0.9
            ax.imshow(
                inkplate,
                extent=(x - w / 2, x + w / 2, h + H / 2, h - H / 2),
                zorder=3.5,
            )
            if caption:
                txt(x, h + H * 0.5 + (5.7 if modern else 4), caption, 5.5, cream, "i")
        chart(y, R, 0)
        txt(210, 570, coords, 5.7, gold, "b", track=0.92)

    def editorial():
        red = "#ce331e"
        ink = "#24201b"
        txt(
            19,
            131,
            label(
                sky["light"],
                {"白昼": "DAY SKY", "夜间": "NIGHT SKY"}.get(sky["light"], "TWILIGHT"),
            ),
            5.2,
            ink,
            "H",
            "left",
            0.8,
        )
        date = date_label(dt, lang, dt.strftime("%d.%m.%Y"))
        txt(
            401,
            119,
            date,
            min(9.6, 94 / width(date, 1, "H")),
            ink,
            "H",
            "right",
        )
        txt(401, 131, time + "  " + offset, 5.6, ink, "h", "right", 0.45)
        circ(210, 329, 192, red, 0.2, red)
        chart(329, 192, 1)
        line(19, 541, 401, 541, ink, 0.38)
        txt(401, 566, coords, 5.5 if lang == "both" else 6.4, red, "H", "right")

    celestial_pole = None

    def celestial():
        nonlocal celestial_pole
        y = 239
        R = 187
        celestial_pole = _celestial_pole(rotation)
        chart(y, R, 2)
        circ(210, y, R, "#b4e3ff", 0.27, a=0.76)
        gold = "#f6d7a1"
        txt(210, 567, stamp + "   ·   " + time + "   " + offset, 7, gold, "b")

    def archive():
        fg = "#e0f4e7"
        a = "#ffb360"
        g = "#7fc3bc"
        date = date_label(dt, lang, dt.strftime("%Y.%m.%d"))
        txt(
            400,
            29,
            date,
            min(8, 92 / width(date, 1, "m")),
            a,
            "m",
            "right",
        )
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
                compass("NESW"[j // 6]) if j % 6 == 0 else str(15 * j) + "°",
                7 if not j % 6 else 4.9,
                a if not j % 6 else g,
                "m",
            )
        x, h, alt = ecliptic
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
            (
                20,
                label("纬度", "LATITUDE"),
                f"{abs(lat):.3f}° " + compass("N" if lat >= 0 else "S"),
            ),
            (
                151,
                label("经度", "LONGITUDE"),
                f"{abs(lon):.3f}° " + compass("E" if lon >= 0 else "W"),
            ),
            (289, label("恒星 ≤ 6.5 等", "STARS  ≤  6.5 MAG"), f"{len(sel):,}"),
        ]:
            txt(x, 478, k, 5, g, "m", "left", 0.36)
            txt(x, 496, v, 10.2, fg, "m", "left")
        line(20, 509, 400, 509, g, 0.26)
        line(20, 525, 38, 525, a, 0.64)
        txt(43, 527, label("黄道", "ECLIPTIC"), 5.5, a, "m", "left")
        txt(
            400,
            527,
            "HIPPARCOS   /   " + eph_name.upper().split(".")[0],
            5.5,
            g,
            "m",
            "right",
        )

    try:
        fn = (museum, editorial, celestial, archive)
        k = ("museum", "editorial", "celestial", "archive").index(edition)
        fn[k]()
        items = layers_for(ax, k)
        if celestial_pole is not None:
            if inline_images:
                jpeg = celestial_texture_jpeg(celestial_pole, quality)
                src = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
            else:
                src = None
            items.insert(0, ["img", -3, 26, 426, 426, src])
        result = {
            "items": items + words["items"],
            "word_count": len(words["items"]),
            "daylight": daylight,
            "sky": sky,
            "reading": reading.notes(ev, sky, sel, planets, edition, options, used),
            "min_scale": words["min_scale"],
            "plates": plates,
            "stars": len(sel),
            "utc": ev.utc_dt.isoformat(),
            "bodies": list(planets),
        }
        if celestial_pole is not None and not inline_images:
            result["celestial_pole"] = celestial_pole
        return result
    finally:
        f.clear()
