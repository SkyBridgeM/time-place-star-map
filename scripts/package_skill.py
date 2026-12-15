"""Build the standalone Agent Skill archive from the validated file list."""

import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from scripts.validate_skill import SKILL_FILES, validate


def package(root: Path, destination: Path) -> Path:
    errors = validate(root)
    if errors:
        raise ValueError("\n".join(errors))
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]
    destination.mkdir(exist_ok=True, parents=True)
    target = destination / f"{project['name']}-skill-v{project['version']}.zip"
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as archive:
        for name in SKILL_FILES:
            archive.write(root / name, f"{project['name']}/{name}")
    return target


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    print(package(root, root / "dist"))
