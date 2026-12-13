"""Photo scanning, EXIF-corrected caching, and on-demand rclone sync."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from backend.config import CACHE_DIR, ConfigStore

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
THUMB_CACHE_DIR = CACHE_DIR / "photos"


@dataclass
class PhotoEntry:
    id: str
    filename: str
    path: Path
    mtime: float
    size: int


class PhotoService:
    """Manages local photo indexing, 480x320-friendly cached rendering, and rclone sync."""

    def __init__(self, store: ConfigStore) -> None:
        self.store = store
        self._sync_lock = threading.Lock()
        self._sync_state: dict[str, Any] = {
            "running": False,
            "last_run": None,
            "last_status": "idle",
            "last_message": "Synced via cron every 5 min",
        }
        THUMB_CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def _make_id(self, rel_path: str) -> str:
        return hashlib.sha1(rel_path.encode("utf-8")).hexdigest()[:16]

    def list_photos(self) -> tuple[Path, list[PhotoEntry]]:
        photo_dir = self.store.resolve_photo_dir()
        if not photo_dir.exists() or not photo_dir.is_dir():
            return photo_dir, []

        entries: list[PhotoEntry] = []
        for path in sorted(photo_dir.rglob("*")):
            if not path.is_file():
                continue
            if path.name.startswith("."):
                continue
            if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            rel = path.relative_to(photo_dir).as_posix()
            entries.append(
                PhotoEntry(
                    id=self._make_id(rel),
                    filename=path.name,
                    path=path,
                    mtime=stat.st_mtime,
                    size=stat.st_size,
                )
            )
        # Newest first by default; frontend handles shuffle when enabled
        entries.sort(key=lambda e: e.mtime, reverse=True)
        return photo_dir, entries

    def get_photo_by_id(self, photo_id: str) -> PhotoEntry | None:
        _, entries = self.list_photos()
        for entry in entries:
            if entry.id == photo_id:
                return entry
        return None

    def get_optimized_image_path(
        self, entry: PhotoEntry, max_width: int = 960, max_height: int = 640
    ) -> Path:
        """Return EXIF-oriented, resized JPEG cached on disk for fast Pi rendering."""
        cache_key = f"{entry.id}_{int(entry.mtime)}_{max_width}x{max_height}.jpg"
        cached = THUMB_CACHE_DIR / cache_key
        if cached.exists():
            return cached

        THUMB_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        try:
            with Image.open(entry.path) as img:
                img = ImageOps.exif_transpose(img)
                if img.mode not in ("RGB",):
                    img = img.convert("RGB")
                img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
                tmp = cached.with_suffix(".tmp")
                img.save(tmp, format="JPEG", quality=86, optimize=True)
                tmp.replace(cached)
            return cached
        except Exception:
            # Fallback to original file if Pillow cannot decode
            return entry.path

    def get_sync_status(self) -> dict[str, Any]:
        with self._sync_lock:
            return dict(self._sync_state)

    def trigger_rclone_sync(self) -> dict[str, Any]:
        """Run rclone sync in a background thread matching the Pi's existing cron command."""
        with self._sync_lock:
            if self._sync_state["running"]:
                return dict(self._sync_state)

        rclone_bin = shutil.which("rclone")
        if not rclone_bin:
            with self._sync_lock:
                self._sync_state.update(
                    {
                        "running": False,
                        "last_run": time.time(),
                        "last_status": "unavailable",
                        "last_message": "rclone is not installed on this machine",
                    }
                )
                return dict(self._sync_state)

        cfg = self.store.get()
        remote = cfg.photos.rclone_remote
        target_dir = Path(cfg.photos.directory).expanduser()

        def _worker() -> None:
            started = time.time()
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
                cmd = [
                    rclone_bin,
                    "sync",
                    "--fast-list",
                    remote,
                    str(target_dir),
                    "--include",
                    "*.{jpg,jpeg,png,JPG,JPEG,PNG,webp,WEBP}",
                ]
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=180,
                    check=False,
                )
                if proc.returncode == 0:
                    _, photos = self.list_photos()
                    status = "ok"
                    msg = f"Synced {len(photos)} photos in {time.time() - started:.1f}s"
                else:
                    status = "error"
                    stderr = (proc.stderr or proc.stdout or "rclone failed").strip()
                    msg = stderr.splitlines()[-1][:140]
            except Exception as exc:
                status = "error"
                msg = str(exc)[:140]

            with self._sync_lock:
                self._sync_state.update(
                    {
                        "running": False,
                        "last_run": time.time(),
                        "last_status": status,
                        "last_message": msg,
                    }
                )

        with self._sync_lock:
            self._sync_state.update(
                {
                    "running": True,
                    "last_status": "syncing",
                    "last_message": f"Syncing {remote}...",
                }
            )
            state_copy = dict(self._sync_state)

        threading.Thread(target=_worker, daemon=True).start()
        return state_copy
