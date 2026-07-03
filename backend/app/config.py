"""Application settings, persisted as JSON in the user's app-data directory."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from pydantic import BaseModel

APP_NAME = "TorrentHealer"


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    d = Path(base) / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def resume_dir() -> Path:
    d = app_data_dir() / "resume"
    d.mkdir(parents=True, exist_ok=True)
    return d


def default_download_dir() -> str:
    return str(Path.home() / "Downloads" / APP_NAME)


class HealthSettings(BaseModel):
    enabled: bool = True
    check_interval_seconds: int = 10
    stall_minutes: float = 3.0
    min_seeds: int = 3
    step_cooldown_seconds: int = 45
    exhausted_retry_minutes: int = 60


class Settings(BaseModel):
    download_dir: str = default_download_dir()
    listen_port: int = 6881
    enable_upnp: bool = True
    enable_dht: bool = True
    enable_pex: bool = True
    enable_lsd: bool = True
    download_limit_kib: int = 0  # 0 = unlimited
    upload_limit_kib: int = 0
    max_connections: int = 200
    health: HealthSettings = HealthSettings()


_lock = threading.Lock()


def settings_path() -> Path:
    return app_data_dir() / "settings.json"


def load_settings() -> Settings:
    p = settings_path()
    if p.exists():
        try:
            return Settings.model_validate_json(p.read_text(encoding="utf-8"))
        except Exception:
            pass  # corrupt/outdated file falls back to defaults
    return Settings()


def save_settings(settings: Settings) -> None:
    with _lock:
        settings_path().write_text(
            json.dumps(settings.model_dump(), indent=2), encoding="utf-8"
        )
