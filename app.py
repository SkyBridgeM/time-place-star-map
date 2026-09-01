"""Browser-first launcher for the Time & Place Star Map GUI."""

from __future__ import annotations

import argparse
import os

from time_place_star_map.gui import APP_TITLE, NICEGUI_AVAILABLE, create_app, ui


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Launch the local star-map GUI in a browser.")
    parser.add_argument("--host", default=os.environ.get("TPSM_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("TPSM_PORT", "8080")))
    parser.add_argument("--reload", action="store_true", help="Enable NiceGUI development reload.")
    parser.add_argument("--native", action="store_true", help="Opt in to NiceGUI's native window when supported.")
    args = parser.parse_args(argv)

    if not NICEGUI_AVAILABLE:
        print(
            "NiceGUI is not installed. Install the optional GUI dependencies with:\n"
            "  python -m pip install -r requirements-gui.txt"
        )
        return 1

    create_app()
    run_options = {
        "title": APP_TITLE,
        "host": args.host,
        "port": args.port,
        "reload": args.reload,
    }
    if args.native:
        run_options["native"] = True
    ui.run(**run_options)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
