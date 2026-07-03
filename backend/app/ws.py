"""WebSocket hub: pushes state snapshots every second plus health events."""

from __future__ import annotations

import asyncio
import logging
import queue

from fastapi import WebSocket, WebSocketDisconnect

from .state import AppState

log = logging.getLogger(__name__)


class WsHub:
    def __init__(self, state: AppState):
        self.state = state
        self.clients: set[WebSocket] = set()

    async def handle(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)
        try:
            await ws.send_json(self.state.snapshot())
            while True:
                await ws.receive_text()  # client messages are ignored; keepalive only
        except WebSocketDisconnect:
            pass
        finally:
            self.clients.discard(ws)

    async def broadcast(self, message: dict) -> None:
        dead = []
        for ws in self.clients:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def run(self) -> None:
        """Broadcast loop: snapshots at 1 Hz, health events as they arrive."""
        while True:
            try:
                while True:
                    event = self.state.events.get_nowait()
                    await self.broadcast(event)
            except queue.Empty:
                pass
            if self.clients:
                await self.broadcast(self.state.snapshot())
            await asyncio.sleep(1)
