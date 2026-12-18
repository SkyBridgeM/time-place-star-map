"""Observer-dependent lunar geometry and the notes shared by Studio and print."""

from datetime import timedelta
from math import atan2, cos, degrees, pi, radians, sin
from zoneinfo import ZoneInfo

import numpy as np
from skyfield import almanac
from skyfield.searchlib import find_maxima, find_minima

from .astronomy import BRIGHT_STAR_NAMES, PLANET_SPECS
from .language import NAMES as OBJECTS
from .language import choose, direction

PHASES = ("新月", "蛾眉月", "上弦月", "盈凸月", "满月", "亏凸月", "下弦月", "残月")
NAMES = {key: OBJECTS[key] for key in PLANET_SPECS}


def phase_name(phase):
    # Give the four principal events a roughly one-day window.
    quarter, delta = divmod(phase, 90)
    step = 0 if delta <= 6 else 2 if delta >= 84 else 1
    return PHASES[(2 * int(quarter) + step) % 8]


def sunlight(alt):
    for threshold, name in [
        (0, "白昼"),
        (-6, "民用晨昏"),
        (-12, "航海晨昏"),
        (-18, "天文晨昏"),
    ]:
        if alt >= threshold:
            return name
    return "夜间"


def polar_day(ev, observer, sun, ts):
    if abs(ev.latitude) < 65:
        return ""
    start = ev.utc_dt.astimezone(ZoneInfo(ev.timezone)).replace(
        hour=0, minute=0, second=0, microsecond=0, fold=0
    )
    t0, t1 = map(ts.from_datetime, (start, start + timedelta(days=1)))

    def height(t):
        return observer.at(t).observe(sun).apparent().altaz()[0].degrees

    height.step_days = 1 / 12
    values = [height(t0), height(t1)]
    for search in (find_minima, find_maxima):
        values.extend(search(t0, t1, height)[1])
    return "极昼" if min(values) >= 0 else "极夜" if max(values) < 0 else ""


def limb_angle(moon, sun):
    """Project the local great-circle tangent towards the Sun, x right, y down."""
    h, az = map(radians, moon)
    s, a = map(radians, sun)
    z = pi / 2 - h
    up = cos(h) * sin(s) - sin(h) * cos(s) * cos(a - az)
    across = cos(s) * sin(a - az) * (z / sin(z) if z else 1)
    return degrees(
        atan2(up * cos(az) + across * sin(az), up * sin(az) - across * cos(az))
    )


def lunar_shape(fraction, angle):
    # A semicircle and the projected terminator ellipse enclose fraction*pi.
    t = np.linspace(-pi / 2, pi / 2, 97)
    x, y = np.cos(t), np.sin(t)
    points = np.column_stack(
        (np.r_[x, (1 - 2 * fraction) * x[::-1]], np.r_[y, y[::-1]])
    )
    a = radians(angle)
    return points @ np.array([[cos(a), sin(a)], [-sin(a), cos(a)]])


def observe(ev, eph, observer, obs):
    positions = {}
    for name, target in [("Moon", "moon"), ("Sun", "sun")]:
        apparent = obs.observe(eph[target]).apparent()
        alt, az, _ = apparent.altaz()
        positions[name] = (float(alt.degrees), float(az.degrees))
        if name == "Moon":
            fraction = float(apparent.fraction_illuminated(eph["sun"]))
    phase = float(almanac.moon_phase(eph, obs.t).degrees)
    return {
        "positions": positions,
        "phase": phase,
        "moon": phase_name(phase),
        "fraction": fraction,
        "angle": limb_angle(positions["Moon"], positions["Sun"]),
        "light": sunlight(positions["Sun"][0]),
        "polar": polar_day(ev, observer, eph["sun"], obs.t.ts),
    }


LIGHT = {
    "白昼": "Day",
    "夜间": "Night",
    "民用晨昏": "Civil twilight",
    "天文晨昏": "Astronomical twilight",
    "航海晨昏": "Nautical twilight",
    "极昼": "Polar day",
    "极夜": "Polar night",
}
PHASE_EN = (
    "New moon",
    "Waxing crescent",
    "First quarter",
    "Waxing gibbous",
    "Full moon",
    "Waning gibbous",
    "Last quarter",
    "Waning crescent",
)


def location(pair, lang="zh"):
    alt, az = pair
    key = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((az + 22.5) // 45) % 8]
    return f"{direction(lang, key)} {round(az, 1) % 360:.1f}°   /   {alt:+.1f}°"


def bright_stars(stars):
    named = stars[np.isin(stars.hip, list(BRIGHT_STAR_NAMES))]
    return named[np.argsort(named.magnitude)]


def notes(ev, sky, stars, planets, edition, options, engraved):
    lang = options.get("language", "classic")

    def tr(zh, en):
        return choose(lang, zh, en, zh)

    def loc(pair):
        return location(pair, "zh" if lang == "classic" else lang)

    pos = sky["positions"]
    state = " · ".join(tr(v, LIGHT[v]) for v in (sky["light"], sky["polar"]) if v)
    time = (
        tr("约", "Approx.") + " " if ev.time_precision == "approximate" else ""
    ) + ev.local_dt.strftime("%Y.%m.%d   %H:%M:%S")
    stamp = (
        f"{time}   UTC{ev.utc_offset}    /    {ev.latitude:.3f}°, {ev.longitude:.3f}°"
    )
    moon = (
        tr(sky["moon"], PHASE_EN[PHASES.index(sky["moon"])])
        + " · "
        + tr("受照", "lit")
        + f" {sky['fraction']:.1%}"
    )
    if pos["Moon"][0] < 0:
        moon += " · " + tr("地平线下", "below horizon")
    rows = [
        (state + " · " + tr("太阳", "Sun"), loc(pos["Sun"])),
        (moon, loc(pos["Moon"])),
    ]
    bright = [
        (name if lang == "classic" else tr(OBJECTS[name], name), loc((row.alt, row.az)))
        for row in bright_stars(stars)[:3]
        for name in (BRIGHT_STAR_NAMES[row.hip],)
    ]
    worlds = [
        (tr(name, key), loc(pos[key])) for key, name in NAMES.items() if key in planets
    ]
    legend = []

    def symbol(label, stroke="", fill=""):
        legend.append({"label": label, "stroke": stroke, "fill": fill})

    circle = (
        "M1 5C1 2.79 2.79 1 5 1C7.21 1 9 2.79 9 5C9 7.21 7.21 9 5 9C2.79 9 1 7.21 1 5Z"
    )
    dot = "M3 5C3 2.3 7 2.3 7 5C7 7.7 3 7.7 3 5Z"
    symbol(
        tr(
            "星点越大，星表亮度越高。圆心是天顶，外缘是地平线。",
            "Larger stars are brighter. Centre: zenith. Rim: horizon.",
        ),
        fill="M0 5C0 4 1.5 4 1.5 5C1.5 6 0 6 0 5Z" + dot,
    )
    if worlds:
        if edition == "celestial":
            symbol(
                tr(
                    "行星用小圆点表示，不带外环。",
                    "Planets appear as dots without rings.",
                ),
                fill=dot,
            )
        else:
            symbol(tr("带环圆点表示行星。", "Ringed dots mark planets."), circle, dot)
    if "Moon" in planets:
        points = lunar_shape(sky["fraction"], sky["angle"]) * 4 + 5
        disk = "M" + "L".join(f"{x:.3f} {y:.3f}" for x, y in points) + "Z"
        symbol(
            tr(
                "月盘亮面朝向太阳，大小经过放大。",
                "The enlarged Moon faces the Sun on its lit side.",
            ),
            circle,
            disk,
        )
    if "Sun" in planets:
        symbol(
            tr("带短射线的圆盘表示太阳。", "Short rays mark the Sun."),
            "M5 0L5 2M5 8L5 10M0 5L2 5M8 5L10 5M1 1L3 3M7 7L9 9M1 9L3 7M7 3L9 1",
            dot,
        )
    if edition != "celestial" and options.get("lines", True):
        symbol(
            tr("星间折线勾勒星座。", "Lines trace constellations."), "M0 7L3 2L6 6L10 3"
        )
    if edition in ("museum", "archive"):
        symbol(
            tr(
                "同心圆与辐射线每格分别为高度和方位的 15°。",
                "Circles and spokes mark 15° of altitude and azimuth.",
            ),
            circle + "M0 5L10 5M5 0L5 10",
        )
    if engraved:
        symbol(
            tr("古典版画描绘星座形象。", "Engravings illustrate constellations."),
            "M1 8L5 2L9 8ZM3 8L6 4M5 8L7 5",
        )
    if edition == "archive":
        symbol(
            tr(
                "黄道曲线标示太阳的周年视路径。",
                "The ecliptic traces the annual path of the Sun.",
            ),
            "M0 8C3 0 7 7 10 2",
        )
        if options.get("labels", True):
            symbol(
                "英文标注部分星体名称。"
                if lang == "classic"
                else tr("标注部分星体名称。", "Selected objects are labelled."),
                "M2 9L5 1L8 9M3 6L7 6",
            )
    return {
        "title": tr("那一天的天空", "The sky that day"),
        "axes": tr("方位   /   高度", "Azimuth / Altitude"),
        "key": tr("星体图例", "Legend"),
        "method": tr("观测口径", "Observing notes"),
        "page": "SKY NOTES    /    02" if lang == "classic" else "02",
        "stamp": stamp,
        "state": state,
        "groups": [
            (tr("日月", "Sun and Moon"), rows),
            (
                tr("地平线上方的行星", "Planets above the horizon"),
                worlds
                or [
                    (
                        tr(
                            "水金火木土均在地平线下",
                            "All five planets are below the horizon",
                        ),
                        "",
                    )
                ],
            ),
            (
                tr("亮星选录 · 按星表亮度", "Bright stars by catalogue magnitude"),
                bright,
            ),
        ],
        "legend": legend,
        "guidance": (
            [
                "North up, east left. Azimuth runs east from north. Altitude starts at the horizon.",
                "Solar altitude sets day, civil, nautical and astronomical twilight, then night",
                "at 0°, −6°, −12° and −18°. Polar day and night use the entire local date.",
                "No refraction. Daylight, weather, light pollution and obstacles affect visibility.",
            ]
            if lang == "en"
            else [
                "北上东左。方位自北向东，高度从地平线起算。未计折射。",
                "North up, east left. Azimuth east from north. Altitude above horizon. No refraction.",
                "太阳高度 0°、−6°、−12°、−18° 分隔白昼、三段晨昏与夜间。极昼夜按当地整日判断。",
                "Sun at 0°, −6°, −12°, −18° bounds civil, nautical and astronomical twilight. Polar states use full days.",
                "日光、天气、光污染及遮挡会影响肉眼可见性。",
                "Daylight, weather, light pollution and obstacles affect visibility.",
            ]
            if lang == "both"
            else [
                "北上东左。方位从正北向东量，高度从地平线起算，未计大气折射。",
                "太阳中心高度自 0°、−6°、−12°、−18° 向下依次分隔白昼、",
                "民用、航海、天文晨昏与夜间。极昼或极夜按当地整日判断。",
                "列出几何位置。日光、天气、光污染和遮挡会影响肉眼可见性。",
            ]
        ),
    }
