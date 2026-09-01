#!/usr/bin/env python3
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ALLOWED_FRONTMATTER = {"name", "description", "license", "allowed-tools", "metadata"}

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

    required_files = [
        "requirements.txt",
        "requirements.lock",
        "requirements-dev.txt",
        "scripts/render_star_map.py",
        "scripts/preflight.py",
        "references/astronomy.md",
        "references/design.md",
        "references/print.md",
        "assets/museum-style.yaml",
        "examples/example-config.yaml",
        "tests/test_core.py",
    ]
    for rel in required_files:
        if not (path / rel).exists():
            errors.append(f"Missing package file: {rel}")

    requirements = path / "requirements.txt"
    if requirements.exists() and not re.search(r"^pypdf==[^\n]+$", requirements.read_text(encoding="utf-8"), re.M):
        errors.append("requirements.txt must pin pypdf for PDF MediaBox/TrimBox output")

    renderer = path / "scripts" / "render_star_map.py"
    if renderer.exists() and 'RENDERER_VERSION = "1.3.0"' not in renderer.read_text(encoding="utf-8"):
        errors.append("renderer version must be 1.3.0")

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
