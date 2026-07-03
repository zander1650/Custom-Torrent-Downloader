"""FastAPI app: REST API + WebSocket, serves the built React UI in prod."""

from __future__ import annotations

import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import health, settings, torrents
from .state import AppState
from .ws import WsHub

log = logging.getLogger(__name__)


def frontend_dist() -> Path:
    if getattr(sys, "frozen", False):  # PyInstaller bundle
        return Path(sys._MEIPASS) / "dist"
    return Path(__file__).resolve().parents[2] / "dist"


def create_app(state: AppState) -> FastAPI:
    hub = WsHub(state)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(hub.run())
        yield
        task.cancel()
        state.shutdown()

    app = FastAPI(title="TorrentHealer", lifespan=lifespan)
    app.state.app = state

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(torrents.router)
    app.include_router(health.router)
    app.include_router(settings.router)

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket):
        await hub.handle(ws)

    dist = frontend_dist()
    if dist.exists():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="ui")

    return app
