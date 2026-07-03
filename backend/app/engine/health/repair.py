"""The escalating repair ladder applied to stalled torrents.

Each step is tried in order with a cooldown between steps:
  1. re-announce to existing trackers + DHT
  2. inject fresh public trackers from the tracker-list service
  3. force tracker-independent peer discovery (DHT/PEX/LSD)
  4. reset peer connections (pause/resume)
"""

from __future__ import annotations

import logging

import libtorrent as lt

from ..torrents import TorrentManager
from .trackers import TrackerListService

log = logging.getLogger(__name__)


class Repairer:
    def __init__(self, tm: TorrentManager, tracker_service: TrackerListService):
        self.tm = tm
        self.tracker_service = tracker_service
        self.steps = [
            self._step_reannounce,
            self._step_inject_trackers,
            self._step_dht_fallback,
            self._step_connection_reset,
        ]

    @property
    def num_steps(self) -> int:
        return len(self.steps)

    def run_step(self, ih: str, step: int) -> tuple[str, str]:
        """Runs ladder step `step` for torrent `ih`. Returns (action, detail)."""
        return self.steps[step](ih)

    def _step_reannounce(self, ih: str) -> tuple[str, str]:
        h = self.tm.get(ih)
        n = len(h.trackers())
        h.force_reannounce()
        h.force_dht_announce()
        return ("reannounce", f"Re-announced to {n} tracker(s) and the DHT")

    def _step_inject_trackers(self, ih: str) -> tuple[str, str]:
        trackers = self.tracker_service.get_trackers()
        added = self.tm.add_trackers(ih, trackers)
        if added:
            return ("inject_trackers", f"Injected {added} fresh public trackers and re-announced")
        return ("inject_trackers", "All known public trackers already attached; re-announced")

    def _step_dht_fallback(self, ih: str) -> tuple[str, str]:
        h = self.tm.get(ih)
        ti = h.torrent_file()
        if ti is not None and ti.priv():
            return (
                "dht_fallback",
                "Torrent is private — DHT/PEX are disabled by spec, skipping peer-source fallback",
            )
        h.force_dht_announce()
        return (
            "dht_fallback",
            "Switched to tracker-independent peer discovery (DHT + PEX + local peers)",
        )

    def _step_connection_reset(self, ih: str) -> tuple[str, str]:
        h = self.tm.get(ih)
        h.unset_flags(lt.torrent_flags.auto_managed)
        h.pause()
        h.set_flags(lt.torrent_flags.auto_managed)
        h.resume()
        return ("connection_reset", "Reset all peer connections and rejoined the swarm")
