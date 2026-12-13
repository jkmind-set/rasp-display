"""Cross-platform Raspberry Pi / host system telemetry (zero extra deps)."""

from __future__ import annotations

import os
import platform
import shutil
import socket
import time
from pathlib import Path
from typing import Any


def _read_cpu_temp_c() -> float | None:
    thermal = Path("/sys/class/thermal/thermal_zone0/temp")
    if thermal.exists():
        try:
            raw = thermal.read_text(encoding="utf-8").strip()
            return round(int(raw) / 1000.0, 1)
        except Exception:
            return None
    return None


def _read_mem_percent() -> int | None:
    meminfo = Path("/proc/meminfo")
    if not meminfo.exists():
        return None
    try:
        vals: dict[str, int] = {}
        for line in meminfo.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 2:
                vals[parts[0].rstrip(":")] = int(parts[1])
        total = vals.get("MemTotal", 0)
        avail = vals.get("MemAvailable", vals.get("MemFree", 0))
        if total > 0:
            return round(((total - avail) / total) * 100)
    except Exception:
        return None
    return None


def _read_uptime_seconds() -> int | None:
    uptime = Path("/proc/uptime")
    if uptime.exists():
        try:
            return int(float(uptime.read_text(encoding="utf-8").split()[0]))
        except Exception:
            return None
    return None


def _read_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def get_system_stats(photo_dir: Path, photo_count: int) -> dict[str, Any]:
    disk_target = photo_dir if photo_dir.exists() else Path.cwd()
    try:
        usage = shutil.disk_usage(disk_target)
        disk_pct = round((usage.used / usage.total) * 100)
        disk_free_gb = round(usage.free / (1024**3), 1)
    except Exception:
        disk_pct = None
        disk_free_gb = None

    load_avg = None
    if hasattr(os, "getloadavg"):
        try:
            load_avg = round(os.getloadavg()[0], 2)
        except OSError:
            load_avg = None

    return {
        "hostname": socket.gethostname(),
        "platform": platform.system(),
        "ip": _read_ip(),
        "cpu_temp_c": _read_cpu_temp_c(),
        "load_1m": load_avg,
        "mem_percent": _read_mem_percent(),
        "disk_percent": disk_pct,
        "disk_free_gb": disk_free_gb,
        "uptime_seconds": _read_uptime_seconds(),
        "photo_count": photo_count,
        "timestamp": time.time(),
    }
