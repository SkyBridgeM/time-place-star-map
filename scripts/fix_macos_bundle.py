"""Restore PyInstaller symlinks inside Tauri's macOS .app bundle and rebuild the DMG."""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import plistlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "dist/StarMap"
DEFAULT_APP = ROOT / "desktop/target/release/bundle/macos/StarMap Studio.app"
DEFAULT_DMG_DIR = ROOT / "desktop/target/release/bundle/dmg"
RESOURCE_SUBPATH = Path("Contents/Resources/StarMap")


def entries(root: Path):
    for base, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            if re.search(r" 2(?:\.|$)", name):
                raise ValueError(f"Conflicting copy: {base}/{name}")
            yield Path(base) / name


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def restore_symlinks(source: Path, target: Path) -> dict[str, int]:
    if not source.is_dir():
        raise FileNotFoundError(f"Source onedir not found: {source}")
    if not target.is_dir():
        raise FileNotFoundError(f"Embedded resource dir not found: {target}")

    src_links = sorted(
        (p for p in entries(source) if p.is_symlink()),
        key=lambda p: len(p.parts),
    )

    repaired_files = 0
    repaired_dirs = 0
    saved_bytes = 0

    for src_link in src_links:
        rel = src_link.relative_to(source)
        dst_link = target / rel
        link_target = os.readlink(src_link)
        is_dir_link = src_link.is_dir()

        if dst_link.is_symlink():
            if os.readlink(dst_link) == link_target:
                continue
            dst_link.unlink()
        elif dst_link.exists():
            if dst_link.is_dir():
                shutil.rmtree(dst_link)
            else:
                saved_bytes += dst_link.stat().st_size
                dst_link.unlink()

        dst_link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(link_target, dst_link)
        if is_dir_link:
            repaired_dirs += 1
        else:
            repaired_files += 1

    # Verify symlink parity and regular file parity.
    src_link_map = {
        str(p.relative_to(source)): os.readlink(p)
        for p in entries(source)
        if p.is_symlink()
    }
    dst_link_map = {
        str(p.relative_to(target)): os.readlink(p)
        for p in entries(target)
        if p.is_symlink()
    }
    if src_link_map != dst_link_map:
        raise RuntimeError(
            f"Symlink mismatch after repair: expected {len(src_link_map)}, got {len(dst_link_map)}"
        )

    for rel_str in src_link_map:
        resolved = (target / rel_str).resolve()
        if not resolved.exists():
            raise RuntimeError(
                f"Broken symlink in bundle: {rel_str} -> {src_link_map[rel_str]}"
            )

    src_files = {
        str(p.relative_to(source)): sha256_file(p)
        for p in entries(source)
        if not p.is_symlink() and p.is_file()
    }
    dst_files = {
        str(p.relative_to(target)): sha256_file(p)
        for p in entries(target)
        if not p.is_symlink() and p.is_file()
    }
    if src_files != dst_files:
        only_src = sorted(set(src_files) - set(dst_files))
        only_dst = sorted(set(dst_files) - set(src_files))
        raise RuntimeError(
            f"Regular file mismatch after repair: only_src={only_src[:5]}, only_dst={only_dst[:5]}"
        )

    return {
        "total_symlinks": len(dst_link_map),
        "repaired_file_symlinks": repaired_files,
        "repaired_dir_symlinks": repaired_dirs,
        "saved_bytes": saved_bytes,
        "regular_files": len(dst_files),
    }


def rebuild_dmg(app_path: Path, dmg_path: Path) -> None:
    dmg_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="starmap-dmg-") as tmp:
        stage = Path(tmp) / "stage"
        stage.mkdir()
        staged_app = stage / app_path.name
        subprocess.run(["ditto", str(app_path), str(staged_app)], check=True)
        os.symlink("/Applications", stage / "Applications")
        if dmg_path.exists():
            dmg_path.unlink()
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-volname",
                app_path.stem,
                "-srcfolder",
                str(stage),
                "-ov",
                "-format",
                "UDZO",
                str(dmg_path),
            ],
            check=True,
        )
    subprocess.run(["hdiutil", "verify", str(dmg_path)], check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--app", type=Path, default=DEFAULT_APP)
    parser.add_argument("--dmg", type=Path, default=None)
    parser.add_argument("--skip-dmg", action="store_true")
    args = parser.parse_args(argv)

    target = args.app / RESOURCE_SUBPATH
    stats = restore_symlinks(args.source, target)
    print(
        f"Restored symlinks: total={stats['total_symlinks']} "
        f"(file={stats['repaired_file_symlinks']}, dir={stats['repaired_dir_symlinks']}), "
        f"saved={stats['saved_bytes'] / 1048576:.2f} MiB, "
        f"regular_files={stats['regular_files']}",
        flush=True,
    )

    if not args.skip_dmg:
        dmg_path = args.dmg
        if dmg_path is None:
            with (args.app / "Contents/Info.plist").open("rb") as f:
                version = plistlib.load(f)["CFBundleShortVersionString"]
            arch = {"arm64": "aarch64"}.get(platform.machine(), platform.machine())
            dmg_path = DEFAULT_DMG_DIR / f"{args.app.stem}_{version}_{arch}.dmg"
        rebuild_dmg(args.app, dmg_path)
        print(
            f"Rebuilt and verified DMG: {dmg_path} ({dmg_path.stat().st_size / 1048576:.2f} MiB)",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
