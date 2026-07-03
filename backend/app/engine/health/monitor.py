"""Health monitor: samples torrent stats, drives the health state machine,
and triggers the repair ladder on stalled torrents.

States: healthy -> degraded -> stalled -> repairing -> recovered | exhausted
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable

import libtorrent as lt

from ...config import Settings
from ..torrents import TorrentManager
from .repair import Repairer

log = logging.getLogger(__name__)

HEALTHY = "healthy"
DEGRADED = "degraded"
STALLED = "stalled"
REPAIRING = "repairing"
EXHAUSTED = "exhausted"
COMPLETE = "complete"
IDLE = "idle"  # paused / checking — not monitored

ACTIVE_STATES = {STALLED, REPAIRING, EXHAUSTED}


@dataclass
class TorrentHealth:
    state: str = HEALTHY
    score: int = 100
    message: str = ""
    auto_repair: bool = True
    repair_step: int = 0
    repair_attempts: int = 0
    last_step_time: float = 0.0
    last_progress_time: float = field(default_factory=time.monotonic)
    last_progress_marker: tuple[bool, int] = (False, 0)
    exhausted_at: float = 0.0
    log: deque = field(default_factory=lambda: deque(maxlen=100))


class HealthMonitor:
    def __init__(
        self,
        tm: TorrentManager,
        repairer: Repairer,
        settings: Settings,
        on_event: Callable[[dict], None] | None = None,
    ):
        self.tm = tm
        self.repairer = repairer
        self.settings = settings
        self.on_event = on_event
        self._records: dict[str, TorrentHealth] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._loop, name="health-monitor", daemon=True
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def set_auto_repair(self, ih: str, enabled: bool) -> None:
        rec = self._record(ih)
        rec.auto_repair = enabled
        if not enabled and rec.state in (REPAIRING, EXHAUSTED):
            self._set_state(ih, rec, STALLED, "Auto-repair disabled by user")

    def force_repair(self, ih: str) -> None:
        """User-triggered: start the repair ladder immediately from step 1."""
        rec = self._record(ih)
        rec.repair_step = 0
        rec.last_step_time = 0.0
        rec.repair_attempts += 1
        self._set_state(ih, rec, REPAIRING, "Manual repair started")

    def _record(self, ih: str) -> TorrentHealth:
        with self._lock:
            if ih not in self._records:
                self._records[ih] = TorrentHealth()
            return self._records[ih]

    def get_log(self, ih: str) -> list[dict]:
        return list(self._record(ih).log)

    def get_diagnosis(self, ih: str) -> dict:
        rec = self._record(ih)
        try:
            st = self.tm.get(ih).status()
        except KeyError:
            return {}
        availability = max(st.distributed_copies, 0.0)
        swarm_seeds = max(st.list_seeds, st.num_seeds)
        advice = []
        if not st.has_metadata:
            advice.append(
                "Metadata was never received — no reachable peer has this torrent. "
                "The magnet link may be for dead content."
            )
        elif availability < 1.0 and swarm_seeds == 0:
            advice.append(
                "No complete copy of this torrent is visible in the swarm. "
                "Even with every peer source active it cannot finish. "
                "Consider finding a newer or healthier release of the same content."
            )
        elif swarm_seeds < self.settings.health.min_seeds:
            advice.append(
                f"Only {swarm_seeds} seed(s) known — the download depends on them "
                "coming online. Repair will keep retrying in the background."
            )
        if rec.state == EXHAUSTED:
            advice.append(
                "All repair strategies were tried (re-announce, fresh trackers, "
                "DHT/PEX fallback, connection reset). Retrying hourly."
            )
        return {
            "state": rec.state,
            "score": rec.score,
            "availability": round(availability, 2),
            "swarm_seeds": swarm_seeds,
            "swarm_peers": max(st.list_peers, st.num_peers),
            "repair_attempts": rec.repair_attempts,
            "advice": advice,
        }

    def snapshot_info(self) -> dict[str, dict]:
        """Per-torrent health blob merged into the torrent list snapshot."""
        with self._lock:
            return {
                ih: {
                    "state": r.state,
                    "score": r.score,
                    "message": r.message,
                    "auto_repair": r.auto_repair,
                }
                for ih, r in self._records.items()
            }

    # ---------- main loop ----------

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._tick()
            except Exception:
                log.exception("health tick failed")
            self._stop.wait(self.settings.health.check_interval_seconds)

    def _tick(self) -> None:
        hs = self.settings.health
        now = time.monotonic()
        handles = self.tm.all_handles()

        # drop records for removed torrents
        with self._lock:
            for gone in set(self._records) - set(handles):
                del self._records[gone]

        for ih, h in handles.items():
            if not h.is_valid():
                continue
            st = h.status()
            rec = self._record(ih)

            if bool(st.flags & lt.torrent_flags.paused):
                if rec.state != IDLE:
                    rec.state = IDLE
                    rec.message = "Paused"
                rec.last_progress_time = now
                continue

            if st.is_seeding or st.is_finished:
                if rec.state != COMPLETE:
                    self._set_state(ih, rec, COMPLETE, "Download complete")
                rec.score = 100
                continue

            state_name = str(st.state)
            if state_name in ("checking_files", "checking_resume_data"):
                rec.last_progress_time = now
                continue

            # progress detection covers both payload bytes and metadata arrival
            marker = (st.has_metadata, st.total_done)
            if marker > rec.last_progress_marker:
                rec.last_progress_marker = marker
                rec.last_progress_time = now
                if rec.state in ACTIVE_STATES:
                    rec.repair_step = 0
                    self._set_state(
                        ih, rec, HEALTHY, "Recovered — download is progressing again",
                        event="recovered",
                    )

            swarm_seeds = max(st.list_seeds, st.num_seeds)
            availability = max(st.distributed_copies, 0.0)
            rec.score = self._score(st, swarm_seeds, availability, now, rec)
            stalled_for = now - rec.last_progress_time

            if rec.state in (HEALTHY, DEGRADED):
                if stalled_for > hs.stall_minutes * 60 and st.download_payload_rate == 0:
                    self._set_state(
                        ih, rec, STALLED,
                        f"No data received for {int(stalled_for // 60)} min",
                    )
                    if hs.enabled and rec.auto_repair:
                        rec.repair_step = 0
                        rec.last_step_time = 0.0
                        rec.repair_attempts += 1
                        self._set_state(ih, rec, REPAIRING, "Starting auto-repair")
                elif swarm_seeds < hs.min_seeds or (st.has_metadata and availability < 1.0):
                    if rec.state != DEGRADED:
                        self._set_state(
                            ih, rec, DEGRADED,
                            f"Weak swarm: {swarm_seeds} seed(s), availability {availability:.2f}",
                        )
                elif rec.state != HEALTHY:
                    self._set_state(ih, rec, HEALTHY, "Swarm is healthy")

            elif rec.state == REPAIRING:
                if now - rec.last_step_time >= hs.step_cooldown_seconds:
                    self._run_repair_step(ih, rec, now)

            elif rec.state == EXHAUSTED:
                if now - rec.exhausted_at > hs.exhausted_retry_minutes * 60:
                    rec.repair_step = 0
                    rec.last_step_time = 0.0
                    rec.repair_attempts += 1
                    self._set_state(ih, rec, REPAIRING, "Periodic retry of repair ladder")

    def _run_repair_step(self, ih: str, rec: TorrentHealth, now: float) -> None:
        if rec.repair_step >= self.repairer.num_steps:
            rec.exhausted_at = now
            self._set_state(
                ih, rec, EXHAUSTED,
                "All repair strategies tried without recovery",
                event="exhausted",
            )
            return
        try:
            action, detail = self.repairer.run_step(ih, rec.repair_step)
        except KeyError:
            return
        except Exception as e:
            action, detail = "error", f"Repair step failed: {e}"
            log.exception("repair step %d failed for %s", rec.repair_step, ih)
        rec.repair_step += 1
        rec.last_step_time = now
        rec.message = detail
        self._log_event(ih, rec, "repair_action", detail, action=action)

    @staticmethod
    def _score(st, swarm_seeds: int, availability: float, now: float, rec) -> int:
        score = 100
        if swarm_seeds == 0:
            score -= 40
        elif swarm_seeds < 3:
            score -= 20
        if st.has_metadata and availability < 1.0:
            score -= 25
        elif st.has_metadata and availability < 2.0:
            score -= 10
        stalled_min = (now - rec.last_progress_time) / 60
        if stalled_min > 1:
            score -= min(25, int(stalled_min * 5))
        return max(0, score)

    def _set_state(
        self, ih: str, rec: TorrentHealth, state: str, message: str,
        event: str = "state_change",
    ) -> None:
        rec.state = state
        rec.message = message
        self._log_event(ih, rec, event, message, state=state)

    def _log_event(self, ih: str, rec: TorrentHealth, event: str, detail: str, **extra) -> None:
        entry = {"time": time.time(), "event": event, "detail": detail, **extra}
        rec.log.append(entry)
        log.info("[health] %s %s: %s", ih[:8], event, detail)
        if self.on_event:
            try:
                self.on_event({"type": "health_event", "infohash": ih, **entry})
            except Exception:
                log.exception("health event callback failed")
