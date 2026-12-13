"""Configuration loading, saving, and defaults for rasp-display."""

from __future__ import annotations

import json
import os
import platform
import threading
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = BASE_DIR / "config.json"
EXAMPLE_CONFIG_PATH = BASE_DIR / "config.example.json"
CACHE_DIR = BASE_DIR / ".cache"
SAMPLE_PHOTOS_DIR = BASE_DIR / "sample_photos"


class NightModeConfig(BaseModel):
    enabled: bool = True
    start_hour: int = Field(default=22, ge=0, le=23)
    end_hour: int = Field(default=7, ge=0, le=23)
    brightness: int = Field(default=35, ge=10, le=100)


class DisplayConfig(BaseModel):
    width: int = 480
    height: int = 320
    brightness: int = Field(default=100, ge=15, le=100)
    night_mode: NightModeConfig = Field(default_factory=NightModeConfig)
    idle_return_seconds: int = Field(default=120, ge=0, le=3600)


class PhotosConfig(BaseModel):
    directory: str = "~/Pictures/frame"
    rclone_remote: str = "gdrive:PhotoFrame"
    interval_seconds: int = Field(default=10, ge=3, le=600)
    shuffle: bool = True
    fit_mode: str = Field(default="cover", pattern="^(cover|contain)$")
    show_overlay: bool = True
    ken_burns: bool = False


class WeatherConfig(BaseModel):
    location_name: str = "Singapore"
    latitude: float = 1.3521
    longitude: float = 103.8198
    units: str = Field(default="celsius", pattern="^(celsius|fahrenheit)$")


class FeedItemConfig(BaseModel):
    name: str
    url: str


class SmartHomeDeviceConfig(BaseModel):
    id: str
    name: str
    icon: str = "bulb"
    type: str = Field(default="demo", pattern="^(demo|home_assistant|webhook)$")
    state: bool = False
    subtitle: str = ""
    entity_id: str = ""
    webhook_on: str = ""
    webhook_off: str = ""
    webhook_method: str = "POST"


class SmartHomeConfig(BaseModel):
    home_assistant_url: str = ""
    home_assistant_token: str = ""
    devices: list[SmartHomeDeviceConfig] = Field(default_factory=list)


class TrackMateConfig(BaseModel):
    enabled: bool = True
    base_url: str = "http://192.168.1.230:8090"
    api_token: str = ""
    poll_interval_seconds: float = Field(default=1.5, ge=0.5, le=10.0)
    wake_mode: str = Field(default="online", pattern="^(online|moving)$")
    auto_wake_on_move: bool = True
    auto_return_seconds: int = Field(default=30, ge=0, le=600)
    demo_mode: bool = False


class AppConfig(BaseModel):
    display: DisplayConfig = Field(default_factory=DisplayConfig)
    photos: PhotosConfig = Field(default_factory=PhotosConfig)
    weather: WeatherConfig = Field(default_factory=WeatherConfig)
    feeds: list[FeedItemConfig] = Field(default_factory=list)
    smarthome: SmartHomeConfig = Field(default_factory=SmartHomeConfig)
    trackmate: TrackMateConfig = Field(default_factory=TrackMateConfig)


class ConfigStore:
    """Thread-safe JSON-backed configuration manager."""

    def __init__(self, path: Path | None = None) -> None:
        env_path = os.environ.get("RASP_DISPLAY_CONFIG")
        self.path = Path(env_path) if env_path else (path or DEFAULT_CONFIG_PATH)
        self._lock = threading.RLock()
        self._config = self._load()

    def _load(self) -> AppConfig:
        source_path = self.path if self.path.exists() else EXAMPLE_CONFIG_PATH
        if source_path.exists():
            raw = json.loads(source_path.read_text(encoding="utf-8"))
            cfg = AppConfig.model_validate(raw)
        else:
            cfg = AppConfig()

        # Environment variable overrides for flexible deployment/dev
        photo_dir_env = os.environ.get("RASP_DISPLAY_PHOTO_DIR")
        if photo_dir_env:
            cfg.photos.directory = photo_dir_env
        ha_url = os.environ.get("HA_URL")
        if ha_url:
            cfg.smarthome.home_assistant_url = ha_url
        ha_token = os.environ.get("HA_TOKEN")
        if ha_token:
            cfg.smarthome.home_assistant_token = ha_token
        tm_url = os.environ.get("TRACKMATE_URL")
        if tm_url:
            cfg.trackmate.base_url = tm_url
        tm_token = os.environ.get("TRACKMATE_API_TOKEN")
        if tm_token:
            cfg.trackmate.api_token = tm_token
        tm_demo = os.environ.get("TRACKMATE_DEMO")
        if tm_demo is not None:
            cfg.trackmate.demo_mode = tm_demo.strip().lower() in ("1", "true", "yes", "on")

        return cfg

    def get(self) -> AppConfig:
        with self._lock:
            return self._config.model_copy(deep=True)

    def resolve_photo_dir(self) -> Path:
        """Return configured photo directory, falling back to sample_photos on desktop/WSL dev."""
        with self._lock:
            configured = Path(self._config.photos.directory).expanduser()
            is_demo = self._config.trackmate.demo_mode
        if configured.exists() and configured.is_dir():
            return configured
        is_wsl = "microsoft" in platform.release().lower()
        if (platform.system() != "Linux" or is_wsl or is_demo) and SAMPLE_PHOTOS_DIR.exists():
            return SAMPLE_PHOTOS_DIR
        return configured

    def update(self, patch: dict[str, Any]) -> AppConfig:
        with self._lock:
            merged = _deep_merge(self._config.model_dump(), patch)
            self._config = AppConfig.model_validate(merged)
            self.save()
            return self._config.model_copy(deep=True)

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(self._config.model_dump(), indent=2),
                encoding="utf-8",
            )
            tmp.replace(self.path)


def _deep_merge(base: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


config_store = ConfigStore()
