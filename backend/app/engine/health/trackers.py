"""Fetches and caches the ngosang/trackerslist public tracker list."""

from __future__ import annotations

import logging
import time

import httpx

from ...config import app_data_dir

log = logging.getLogger(__name__)

TRACKER_LIST_URLS = [
    "https://raw.githubusercontent.com/ngosang/trackerslist/master/trackers_best.txt",
    "https://cdn.jsdelivr.net/gh/ngosang/trackerslist@master/trackers_best.txt",
]
CACHE_MAX_AGE = 24 * 3600

# used when the cache is empty and the fetch fails (offline first run)
FALLBACK_TRACKERS = [
    "udp://tracker.opentrackr.org:1337/announce",
    "udp://open.demonii.com:1337/announce",
    "udp://open.stealth.si:80/announce",
    "udp://tracker.torrent.eu.org:451/announce",
    "udp://exodus.desync.com:6969/announce",
    "udp://tracker.theoks.net:6969/announce",
    "udp://explodie.org:6969/announce",
    "udp://opentracker.io:6969/announce",
    "http://tracker.openbittorrent.com:80/announce",
    "udp://tracker.tiny-vps.com:6969/announce",
]


class TrackerListService:
    def __init__(self):
        self._cache_file = app_data_dir() / "trackers_cache.txt"
        self._trackers: list[str] = []
        self._fetched_at = 0.0
        self._load_cache()

    def _load_cache(self) -> None:
        if self._cache_file.exists():
            lines = self._cache_file.read_text(encoding="utf-8").splitlines()
            self._trackers = [l.strip() for l in lines if l.strip()]
            self._fetched_at = self._cache_file.stat().st_mtime

    def get_trackers(self) -> list[str]:
        """Returns the freshest tracker list available, refreshing if stale."""
        if time.time() - self._fetched_at > CACHE_MAX_AGE:
            self._refresh()
        return self._trackers or FALLBACK_TRACKERS

    def _refresh(self) -> None:
        for url in TRACKER_LIST_URLS:
            try:
                resp = httpx.get(url, timeout=10, follow_redirects=True)
                resp.raise_for_status()
                trackers = [l.strip() for l in resp.text.splitlines() if l.strip()]
                if trackers:
                    self._trackers = trackers
                    self._fetched_at = time.time()
                    self._cache_file.write_text(
                        "\n".join(trackers), encoding="utf-8"
                    )
                    log.info("refreshed tracker list: %d trackers", len(trackers))
                    return
            except Exception as e:
                log.warning("tracker list fetch failed from %s: %s", url, e)
        # keep whatever we had; retry next time get_trackers() is called
        self._fetched_at = time.time() - CACHE_MAX_AGE + 600
