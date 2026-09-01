#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path

REQUIRED = [
    "skyfield",
    "numpy",
    "pandas",
    "matplotlib",
    "geopy",
    "timezonefinder",
    "yaml",
    "fontTools",
    "pypdf",
]

def main() -> int:
    parser = argparse.ArgumentParser(description="Check dependencies and optional request fonts.")
    parser.add_argument(
        "--config",
        help="Optional request YAML whose user-visible text should be checked for glyph coverage.",
    )
    args = parser.parse_args()
    missing = []
    print("Time & Place Star Map — preflight")
    print(f"Python: {sys.version.split()[0]}")
    for name in REQUIRED:
        try:
            mod = importlib.import_module(name)
            ver = getattr(mod, "__version__", "installed")
            print(f"[OK] {name}: {ver}")
        except Exception as exc:
            print(f"[MISSING] {name}: {exc}")
            missing.append(name)

    try:
        import zoneinfo
        zoneinfo.ZoneInfo("Europe/London")
        print("[OK] IANA timezone data")
    except Exception as exc:
        print(f"[MISSING] timezone data: {exc}")
        missing.append("tzdata")

    if args.config and not missing:
        try:
            from render_star_map import (
                STYLE_PATH,
                _legacy_overrides,
                choose_font,
                deep_merge,
                load_yaml,
                resolve_print_dimensions,
            )

            config_path = Path(args.config).expanduser().resolve()
            cfg = load_yaml(config_path)
            event = cfg.get("event") or {}
            poster = cfg.get("poster") or {}
            display = cfg.get("display_metadata") or cfg.get("display") or {}
            visible_text = [
                event.get("display_place") or event.get("place") or "",
                display.get("title", poster.get("title", "")) or "",
                display.get("custom_message", poster.get("custom_message", "")) or "",
            ]
            artwork_text = " ".join(str(value) for value in visible_text if value)
            selected = choose_font(artwork_text or "NIGHT SKY")
            print(f"[OK] artwork font coverage: {selected}")
        except Exception as exc:
            print(f"[MISSING] artwork font coverage: {exc}")
            missing.append("compatible local font")

        try:
            style_print = load_yaml(STYLE_PATH).get("print") or {}
            legacy_print = _legacy_overrides(poster)[2]
            requested_print = deep_merge(style_print, legacy_print)
            requested_print = deep_merge(requested_print, cfg.get("print") or {})
            dimensions = resolve_print_dimensions(requested_print)
            print(
                "[OK] print dimensions: "
                f"{dimensions.trim_width_mm:g} × {dimensions.trim_height_mm:g} mm trim; "
                f"{dimensions.document_width_mm:g} × {dimensions.document_height_mm:g} mm document"
            )
        except Exception as exc:
            print(f"[INVALID] print dimensions: {exc}")
            missing.append("valid print dimensions")

    if missing:
        print("\nInstall dependencies with:")
        print("  python -m pip install -r requirements.txt")
        return 1

    print("\nEnvironment looks ready.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
