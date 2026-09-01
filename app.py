"""Browser-first launcher for the Time & Place Star Map GUI."""

from __future__ import annotations

import argparse
import ipaddress
import os


def is_loopback_host(host: str) -> bool:
    """Return whether *host* is an explicit local-only bind address.

    ``localhost`` is treated as loopback for convenience. Hostnames other
    than localhost are deliberately considered remote because resolving them
    here would make the safety check dependent on DNS state.
    """

    normalized = str(host or "").strip().casefold()
    if normalized == "localhost":
        return True
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Launch the local star-map GUI in a browser.")
    parser.add_argument("--host", default=os.environ.get("TPSM_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("TPSM_PORT", "8080")))
    parser.add_argument("--reload", action="store_true", help="Enable NiceGUI development reload.")
    parser.add_argument("--native", action="store_true", help="Opt in to NiceGUI's native window when supported.")
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Allow binding a non-loopback host (use only on a trusted network).",
    )
    args = parser.parse_args(argv)

    if not is_loopback_host(args.host) and not args.allow_remote:
        print(
            f"Refusing remote host {args.host!r}. This application is designed for local use. "
            "Use --allow-remote only on a trusted network."
        )
        return 2

    # Import the optional GUI only after argument and host validation. This
    # keeps a refused remote bind fast and leaves ``app.py`` importable in a
    # core-only environment.
    from time_place_star_map.gui import APP_TITLE, NICEGUI_AVAILABLE, create_app, ui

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
