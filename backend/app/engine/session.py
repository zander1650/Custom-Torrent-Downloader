"""libtorrent session lifecycle: settings, alert loop, session-level stats."""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable

import libtorrent as lt

from ..config import Settings

log = logging.getLogger(__name__)

DHT_BOOTSTRAP = (
    "router.bittorrent.com:6881,router.utorrent.com:6881,"
    "dht.transmissionbt.com:6881,dht.libtorrent.org:25401"
)


def _session_settings(settings: Settings) -> dict:
    return {
        "user_agent": "TorrentHealer/1.0",
        "listen_interfaces": f"0.0.0.0:{settings.listen_port}",
        "enable_dht": settings.enable_dht,
        "enable_lsd": settings.enable_lsd,
        "enable_upnp": settings.enable_upnp,
        "enable_natpmp": settings.enable_upnp,
        "dht_bootstrap_nodes": DHT_BOOTSTRAP,
        "download_rate_limit": settings.download_limit_kib * 1024,
        "upload_rate_limit": settings.upload_limit_kib * 1024,
        "connections_limit": settings.max_connections,
        "alert_mask": (
            lt.alert.category_t.error_notification
            | lt.alert.category_t.status_notification
            | lt.alert.category_t.storage_notification
            | lt.alert.category_t.tracker_notification
        ),
    }


class SessionManager:
    """Owns the lt.session, its alert-processing thread and session stats."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.session = lt.session(_session_settings(settings))
        self.dht_nodes = 0
        self._alert_handlers: list[Callable[[lt.alert], None]] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._alert_loop, name="lt-alerts", daemon=True
        )
        self._thread.start()

    def add_alert_handler(self, handler: Callable[[lt.alert], None]) -> None:
        self._alert_handlers.append(handler)

    def apply_settings(self, settings: Settings) -> None:
        self.settings = settings
        self.session.apply_settings(_session_settings(settings))

    def _alert_loop(self) -> None:
        last_stats_post = 0.0
        while not self._stop.is_set():
            now = time.monotonic()
            if now - last_stats_post > 5:
                self.session.post_session_stats()
                last_stats_post = now
            self.session.wait_for_alert(500)
            for alert in self.session.pop_alerts():
                if isinstance(alert, lt.session_stats_alert):
                    # .values is a dict of metric name -> value in the python bindings
                    self.dht_nodes = alert.values.get("dht.dht_nodes", 0)
                    continue
                for handler in self._alert_handlers:
                    try:
                        handler(alert)
                    except Exception:
                        log.exception("alert handler failed on %s", type(alert).__name__)

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)
        self.session.pause()
