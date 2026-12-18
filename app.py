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
    parser.add_argument("--token", default=os.environ.get("TPSM_TOKEN"))
    parser.add_argument("--watch-stdin", action="store_true",
                        help="Exit immediately when the desktop parent's pipe closes.")
    parser.add_argument("--no-browser", action="store_true")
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

    if args.token and not is_loopback_host(args.host):
        parser.error("Token sessions require a loopback host.")
    if args.token is not None and (not args.token or not args.token.isascii()
                                   or not args.token.isprintable() or args.token.strip() != args.token):
        parser.error("Use a non-empty printable ASCII token without surrounding whitespace.")
    if not 0 <= args.port <= 65535:
        parser.error("Invalid port.")

    if args.watch_stdin:
        import threading

        def watch_parent():
            try:
                while os.read(0, 4096):
                    pass
            finally:
                # The parent may have died in the middle of a long render.
                os._exit(0)

        threading.Thread(target=watch_parent, daemon=True).start()

    import json
    import sys
    import webbrowser
    from pathlib import Path
    from urllib.parse import quote

    if getattr(sys, "frozen", False):
        # PyInstaller normally creates a new Matplotlib cache at every launch.
        os.environ["MPLCONFIGDIR"] = str(Path.home() / ("Library/Caches" if sys.platform == "darwin" else ".cache")
                                          / "time-place-star-map" / "mpl")

    import uvicorn
    from time_place_star_map.gui import create_app

    local = is_loopback_host(args.host)
    service = create_app(token=args.token, allow_remote=not local)
    config = uvicorn.Config(service, host=args.host, port=args.port, proxy_headers=False,
                            ws="none", access_log=False)
    # Keep the selected port reserved until Uvicorn takes over the socket.
    with config.bind_socket() as sock:
        host, port = sock.getsockname()[:2]
        url = f"http://{f'[{host}]' if ':' in host else host}:{port}/"
        if args.no_browser and args.port == 0:
            print("READY " + json.dumps(dict(host=host, port=port)), flush=True)
        print(f"Studio {url}", flush=True)
        if not args.no_browser:
            target = url + ("#token=" + quote(args.token, safe="") if args.token else "")
            sock.listen(config.backlog)
            webbrowser.open(target)
        try:
            uvicorn.Server(config).run(sockets=[sock])
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    raise SystemExit(main())
