#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ALLOWED_FRONTMATTER = {"name", "description", "license", "allowed-tools", "metadata"}


# The file-only distribution deliberately omits the web server and test suite.
SKILL_FILES = (
    "SKILL.md",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "requirements.txt",
    "requirements.lock",
    "scripts/generate.py",
    "scripts/validate_skill.py",
    "time_place_star_map/__init__.py",
    "time_place_star_map/astronomy.py",
    "time_place_star_map/artwork.py",
    "time_place_star_map/canvas.py",
    "time_place_star_map/cities.py",
    "time_place_star_map/engine.py",
    "time_place_star_map/errors.py",
    "time_place_star_map/fonts.py",
    "time_place_star_map/models.py",
    "time_place_star_map/mirrors.py",
    "time_place_star_map/render.py",
    "time_place_star_map/reading.py",
    "time_place_star_map/language.py",
    "time_place_star_map/studio/seasons.png",
    "time_place_star_map/export.py",
    "time_place_star_map/studio/atlas.png",
    "time_place_star_map/studio/cities.json",
    "time_place_star_map/studio/design.json",
    "time_place_star_map/studio/fonts/BodoniModa-OFL.txt",
    "time_place_star_map/studio/fonts/EBGaramond-OFL.txt",
    "time_place_star_map/studio/fonts/IBMPlexMono-OFL.txt",
    "time_place_star_map/studio/fonts/Inter-OFL.txt",
    "time_place_star_map/studio/fonts/BodoniModa-Bold.ttf",
    "time_place_star_map/studio/fonts/BodoniModa-Regular.ttf",
    "time_place_star_map/studio/fonts/EBGaramond-Italic.ttf",
    "time_place_star_map/studio/fonts/EBGaramond-Regular.ttf",
    "time_place_star_map/studio/fonts/IBMPlexMono-Regular.ttf",
    "time_place_star_map/studio/fonts/Inter-Bold.ttf",
    "time_place_star_map/studio/fonts/Inter-Regular.ttf",
    "references/astronomy.md",
    "references/design.md",
    "references/print.md",
    "examples/example-config.yaml",
)


def validate(path: Path) -> list[str]:
    errors = []
    skill = path / "SKILL.md"
    if not skill.exists():
        return ["SKILL.md not found"]

    text = skill.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return ["Invalid or missing YAML frontmatter"]

    try:
        fm = yaml.safe_load(m.group(1))
    except Exception as exc:
        return [f"Invalid frontmatter YAML: {exc}"]

    if not isinstance(fm, dict):
        errors.append("Frontmatter must be a mapping")
        return errors

    extra = set(fm) - ALLOWED_FRONTMATTER
    if extra:
        errors.append(f"Unexpected frontmatter keys: {sorted(extra)}")

    for key in ("name", "description"):
        if not fm.get(key):
            errors.append(f"Missing required frontmatter field: {key}")

    name = str(fm.get("name", ""))
    if name and not re.fullmatch(r"[a-z0-9-]{1,64}", name):
        errors.append("name must be lower-case hyphen-case and <=64 chars")

    for rel in SKILL_FILES:
        if not (path / rel).exists():
            errors.append(f"Missing package file: {rel}")

    if name != "time-place-star-map":
        errors.append("Unexpected skill name")

    return errors


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    errors = validate(path)
    if errors:
        print("Skill validation failed:")
        for e in errors:
            print(f" - {e}")
        return 1
    print(f"Skill validation passed: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
