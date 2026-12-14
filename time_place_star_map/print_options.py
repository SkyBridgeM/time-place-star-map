"""Paper labels and editable print inks for the local project editor."""
import re
from scripts.render_star_map import PAPER_MM

PAPER_LABELS = {
    key.lower(): f"{key} · {w:g} × {h:g} mm" if key.startswith("A") else f"{w/10:g} × {h/10:g} cm"
    for key, (w, h) in PAPER_MM.items()
}
PAPER_LABELS["custom"] = "自定义尺寸 · mm"
INKS = ("background", "foreground", "secondary", "title_color")
PALETTES = {
    "午夜金": ("#071A31", "#FFF6DA", "#B4C9DD", "#EFC587"),
    "松针绿": ("#103B32", "#FFF7DC", "#C7DACC", "#E5C892"),
    "朱砂红": ("#B33224", "#FFFAED", "#FBD9C4", "#FFFFFF"),
    "暖白墨色": ("#F7F1E4", "#172E30", "#405E5D", "#853C28"),
    "靛蓝白瓷": ("#F6F7FA", "#123473", "#395277", "#172A58"),
    "黑白": ("#FFFFFF", "#111111", "#444444", "#111111"),
}


def visual_inks(visual):
    fg = visual["foreground"]
    return (visual["background"], fg, visual["secondary"],
            visual.get("typography", {}).get("title_color", fg))


def apply_inks(visual, colors):
    colors = tuple(str(c).strip().upper() for c in colors)
    if len(colors) != len(INKS) or not all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in colors):
        raise ValueError("请输入六位十六进制颜色，例如 #173842。")
    for key, value in zip(INKS[:-1], colors):
        visual[key] = value
    visual.setdefault("typography", {})["title_color"] = colors[-1]
