"""Run Playwright against Studio's real routes on an ephemeral loopback port."""

import socket
import subprocess
from threading import Thread

import uvicorn
from fastapi import FastAPI

from scripts.prepare_studio_data import prepare
from time_place_star_map import StarMapEngine, astronomy, studio_api


def main():
    prepare(astronomy.cache_dir_from_config({}))
    app = FastAPI()
    studio_api.register(app, StarMapEngine(), "/")
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}/"
        sock.listen()
        thread = Thread(target=server.run, kwargs={"sockets": [sock]})
        thread.start()
        try:
            subprocess.run(["node", "tests/run_studio.js", url], check=True, timeout=900)
        finally:
            server.should_exit = True
            thread.join()


if __name__ == "__main__":
    main()
