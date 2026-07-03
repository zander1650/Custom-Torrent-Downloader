"""Torrent lifecycle: add, control, snapshot, and fastresume persistence."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

import libtorrent as lt

from ..config import Settings, resume_dir
from .session import SessionManager

log = logging.getLogger(__name__)

PEER_SOURCE_NAMES = [
    (0x1, "tracker"),
    (0x2, "DHT"),
    (0x4, "PEX"),
    (0x8, "LSD"),
]


def _infohash(handle: lt.torrent_handle) -> str:
    return str(handle.info_hashes().v1)


class TorrentManager:
    def __init__(self, sm: SessionManager, settings: Settings):
        self.sm = sm
        self.settings = settings
        self._lock = threading.Lock()
        self._handles: dict[str, lt.torrent_handle] = {}
        # resume data is saved periodically and on shutdown
        self._pending_resume = 0
        self._resume_done = threading.Event()
        sm.add_alert_handler(self._on_alert)
        self._load_resume_files()
        # periodic saves keep fastresume fresh so a crash doesn't force a recheck
        self._stop_saver = threading.Event()
        self._saver = threading.Thread(
            target=self._resume_saver_loop, name="resume-saver", daemon=True
        )
        self._saver.start()

    def _resume_saver_loop(self) -> None:
        while not self._stop_saver.wait(300):
            self.save_all_resume_data()

    def stop(self) -> None:
        self._stop_saver.set()

    # ---------- adding ----------

    def add_magnet(self, uri: str, save_path: str | None = None) -> str:
        atp = lt.parse_magnet_uri(uri)
        return self._add(atp, save_path)

    def add_torrent_bytes(self, data: bytes, save_path: str | None = None) -> str:
        info = lt.torrent_info(lt.bdecode(data))
        atp = lt.add_torrent_params()
        atp.ti = info
        return self._add(atp, save_path)

    def _add(self, atp: lt.add_torrent_params, save_path: str | None) -> str:
        atp.save_path = save_path or self.settings.download_dir
        Path(atp.save_path).mkdir(parents=True, exist_ok=True)
        atp.flags |= lt.torrent_flags.auto_managed
        handle = self.sm.session.add_torrent(atp)
        ih = _infohash(handle)
        with self._lock:
            self._handles[ih] = handle
        handle.save_resume_data(lt.torrent_handle.save_info_dict)
        log.info("added torrent %s", ih)
        return ih

    # ---------- persistence ----------

    def _load_resume_files(self) -> None:
        for f in resume_dir().glob("*.fastresume"):
            try:
                atp = lt.read_resume_data(f.read_bytes())
                handle = self.sm.session.add_torrent(atp)
                self._handles[_infohash(handle)] = handle
            except Exception:
                log.exception("failed to load resume file %s", f)
        if self._handles:
            log.info("restored %d torrents from resume data", len(self._handles))

    def save_all_resume_data(self, wait: bool = False) -> None:
        with self._lock:
            handles = list(self._handles.values())
        self._resume_done.clear()
        count = 0
        for h in handles:
            if h.is_valid() and h.status().has_metadata:
                h.save_resume_data(lt.torrent_handle.save_info_dict)
                count += 1
        self._pending_resume = count
        if wait and count:
            self._resume_done.wait(timeout=10)

    def _on_alert(self, alert: lt.alert) -> None:
        if isinstance(alert, lt.save_resume_data_alert):
            ih = _infohash(alert.handle)
            data = lt.write_resume_data_buf(alert.params)
            (resume_dir() / f"{ih}.fastresume").write_bytes(data)
            self._resume_countdown()
        elif isinstance(alert, lt.save_resume_data_failed_alert):
            self._resume_countdown()
        elif isinstance(alert, lt.metadata_received_alert):
            # persist metadata as soon as we have it so restarts keep the name/files
            alert.handle.save_resume_data(lt.torrent_handle.save_info_dict)

    def _resume_countdown(self) -> None:
        if self._pending_resume > 0:
            self._pending_resume -= 1
            if self._pending_resume == 0:
                self._resume_done.set()

    # ---------- control ----------

    def get(self, ih: str) -> lt.torrent_handle:
        with self._lock:
            handle = self._handles.get(ih)
        if handle is None or not handle.is_valid():
            raise KeyError(ih)
        return handle

    def all_handles(self) -> dict[str, lt.torrent_handle]:
        with self._lock:
            return dict(self._handles)

    def pause(self, ih: str) -> None:
        h = self.get(ih)
        h.unset_flags(lt.torrent_flags.auto_managed)
        h.pause()

    def resume(self, ih: str) -> None:
        h = self.get(ih)
        h.set_flags(lt.torrent_flags.auto_managed)
        h.resume()

    def recheck(self, ih: str) -> None:
        self.get(ih).force_recheck()

    def reannounce(self, ih: str) -> None:
        h = self.get(ih)
        h.force_reannounce()
        h.force_dht_announce()

    def remove(self, ih: str, delete_files: bool) -> None:
        h = self.get(ih)
        with self._lock:
            self._handles.pop(ih, None)
        flags = lt.session.delete_files if delete_files else 0
        self.sm.session.remove_torrent(h, flags)
        rf = resume_dir() / f"{ih}.fastresume"
        if rf.exists():
            rf.unlink()

    def set_file_priorities(self, ih: str, priorities: list[int]) -> None:
        self.get(ih).prioritize_files(priorities)

    def set_options(
        self,
        ih: str,
        sequential: bool | None = None,
        download_limit_kib: int | None = None,
        upload_limit_kib: int | None = None,
    ) -> None:
        h = self.get(ih)
        if sequential is not None:
            if sequential:
                h.set_flags(lt.torrent_flags.sequential_download)
            else:
                h.unset_flags(lt.torrent_flags.sequential_download)
        if download_limit_kib is not None:
            h.set_download_limit(download_limit_kib * 1024)
        if upload_limit_kib is not None:
            h.set_upload_limit(upload_limit_kib * 1024)

    def add_trackers(self, ih: str, urls: list[str]) -> int:
        """Add trackers the torrent doesn't already have. Returns count added."""
        h = self.get(ih)
        existing = {t["url"] for t in h.trackers()}
        added = 0
        for url in urls:
            if url not in existing:
                h.add_tracker({"url": url, "tier": 10})
                added += 1
        if added:
            h.force_reannounce()
        return added

    # ---------- snapshots ----------

    def snapshot(self, health_info: dict[str, dict] | None = None) -> list[dict]:
        health_info = health_info or {}
        out = []
        for ih, h in self.all_handles().items():
            if not h.is_valid():
                continue
            st = h.status()
            eta = None
            remaining = st.total_wanted - st.total_wanted_done
            if st.download_payload_rate > 0 and remaining > 0:
                eta = remaining // st.download_payload_rate
            paused = bool(st.flags & lt.torrent_flags.paused)
            out.append(
                {
                    "infohash": ih,
                    "name": st.name or ih,
                    "state": "paused" if paused else str(st.state),
                    "paused": paused,
                    "has_metadata": st.has_metadata,
                    "progress": st.progress,
                    "size": st.total_wanted,
                    "downloaded": st.total_wanted_done,
                    "download_rate": st.download_payload_rate,
                    "upload_rate": st.upload_payload_rate,
                    "eta": eta,
                    "num_seeds": st.num_seeds,
                    "num_peers": st.num_peers,
                    "swarm_seeds": max(st.list_seeds, st.num_seeds),
                    "swarm_peers": max(st.list_peers, st.num_peers),
                    "availability": round(max(st.distributed_copies, 0.0), 2),
                    "ratio": round(
                        st.all_time_upload / st.all_time_download, 2
                    )
                    if st.all_time_download > 0
                    else 0.0,
                    "save_path": st.save_path,
                    "sequential": bool(st.flags & lt.torrent_flags.sequential_download),
                    "added_time": st.added_time,
                    "health": health_info.get(ih),
                }
            )
        out.sort(key=lambda t: t["added_time"], reverse=True)
        return out

    def details(self, ih: str) -> dict:
        h = self.get(ih)
        st = h.status()
        files = []
        ti = h.torrent_file()
        if ti is not None:
            fs = ti.files()
            progress = h.file_progress()
            priorities = h.get_file_priorities()
            for i in range(fs.num_files()):
                size = fs.file_size(i)
                files.append(
                    {
                        "index": i,
                        "path": fs.file_path(i),
                        "size": size,
                        "progress": (progress[i] / size) if size else 1.0,
                        "priority": priorities[i],
                    }
                )
        trackers = []
        for t in h.trackers():
            trackers.append(
                {
                    "url": t.get("url", ""),
                    "tier": t.get("tier", 0),
                    "message": t.get("message", ""),
                    "fails": t.get("fails", 0),
                    "verified": t.get("verified", False),
                }
            )
        peers = []
        for p in h.get_peer_info():
            sources = [name for bit, name in PEER_SOURCE_NAMES if p.source & bit]
            peers.append(
                {
                    "ip": f"{p.ip[0]}:{p.ip[1]}",
                    "client": p.client.decode("utf-8", "replace")
                    if isinstance(p.client, bytes)
                    else str(p.client),
                    "progress": p.progress,
                    "download_rate": p.down_speed,
                    "upload_rate": p.up_speed,
                    "sources": sources,
                }
            )
        return {
            "infohash": ih,
            "name": st.name or ih,
            "comment": ti.comment() if ti else "",
            "files": files,
            "trackers": trackers,
            "peers": peers,
            "pieces": ti.num_pieces() if ti else 0,
            "piece_size": ti.piece_length() if ti else 0,
        }
