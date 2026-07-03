"""Wires the engine together and owns its lifecycle."""

from __future__ import annotations

import logging
import queue

from .config import Settings, load_settings, save_settings
from .engine.health.monitor import HealthMonitor
from .engine.health.repair import Repairer
from .engine.health.trackers import TrackerListService
from .engine.session import SessionManager
from .engine.torrents import TorrentManager

log = logging.getLogger(__name__)


class AppState:
    def __init__(self):
        self.settings: Settings = load_settings()
        self.events: queue.Queue[dict] = queue.Queue()
        self.sm = SessionManager(self.settings)
        self.tm = TorrentManager(self.sm, self.settings)
        self.tracker_service = TrackerListService()
        self.repairer = Repairer(self.tm, self.tracker_service)
        self.monitor = HealthMonitor(
            self.tm, self.repairer, self.settings, on_event=self.events.put
        )
        self.monitor.start()

    def update_settings(self, settings: Settings) -> None:
        self.settings = settings
        save_settings(settings)
        self.sm.apply_settings(settings)
        self.tm.settings = settings
        self.monitor.settings = settings

    def snapshot(self) -> dict:
        torrents = self.tm.snapshot(self.monitor.snapshot_info())
        return {
            "type": "snapshot",
            "torrents": torrents,
            "session": {
                "download_rate": sum(t["download_rate"] for t in torrents),
                "upload_rate": sum(t["upload_rate"] for t in torrents),
                "dht_nodes": self.sm.dht_nodes,
            },
        }

    def shutdown(self) -> None:
        log.info("shutting down: saving resume data")
        self.monitor.stop()
        self.tm.stop()
        self.tm.save_all_resume_data(wait=True)
        self.sm.stop()
