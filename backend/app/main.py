"""Entry point: runs the API server and opens the desktop window.

Usage:
  python -m backend.app.main            # prod: serve built UI in a native window
  python -m backend.app.main --dev      # dev: window points at the vite dev server
  python -m backend.app.main --headless # API only, no window (for testing)
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
import time

import uvicorn

from .config import app_data_dir
from .server import create_app
from .state import AppState

HOST = "127.0.0.1"
PORT = 8737
DEV_UI_URL = "http://localhost:5173"


def _setup_logging() -> None:
    handlers = None
    # windowed PyInstaller apps have no std streams; give libraries safe ones
    # and send our logs to a file instead
    if getattr(sys, "frozen", False) and (sys.stdout is None or sys.stderr is None):
        devnull = open(os.devnull, "w", encoding="utf-8")
        sys.stdout = sys.stdout or devnull
        sys.stderr = sys.stderr or devnull
        handlers = [logging.FileHandler(app_data_dir() / "app.log", encoding="utf-8")]
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true", help="point window at vite dev server")
    parser.add_argument("--headless", action="store_true", help="run API only, no window")
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()

    _setup_logging()

    state = AppState()
    app = create_app(state)
    config = uvicorn.Config(app, host=HOST, port=args.port, log_level="warning")
    server = uvicorn.Server(config)

    if args.headless:
        server.run()
        return

    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)

    import webview

    url = DEV_UI_URL if args.dev else f"http://{HOST}:{args.port}"
    webview.create_window(
        "TorrentHealer", url, width=1280, height=800, min_size=(900, 600)
    )
    webview.start()

    # window closed: trigger uvicorn shutdown (lifespan saves resume data)
    server.should_exit = True
    thread.join(timeout=15)


if __name__ == "__main__":
    main()
