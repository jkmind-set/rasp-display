"""TrackMate companion proxy service with caching, offline backoff, and Demo Mode."""

from __future__ import annotations

import io
import math
import time
from typing import Any

import httpx
from PIL import Image, ImageDraw

from backend.config import ConfigStore

DEFAULT_ROOMS: list[dict[str, Any]] = [
    {"id": "hallway", "name": "Hallway", "x": 0.0, "y": 0.0, "yaw": 0.0, "description": "Central hallway"},
    {"id": "bedroom", "name": "Bedroom", "x": 0.1, "y": 3.2, "yaw": 0.0, "description": "North bedroom"},
    {"id": "study", "name": "Study", "x": 2.0, "y": 0.6, "yaw": 0.0, "description": "East study"},
    {"id": "hall", "name": "Hall", "x": 0.4, "y": -2.1, "yaw": 0.0, "description": "South-central hall"},
    {"id": "portico", "name": "Portico", "x": -2.8, "y": -4.3, "yaw": 0.0, "description": "Southwest portico"},
    {"id": "kitchen", "name": "Kitchen", "x": -2.8, "y": -2.2, "yaw": 0.0, "description": "West kitchen"},
]

DEFAULT_MAP_META: dict[str, Any] = {
    "width": 196,
    "height": 193,
    "resolution": 0.05,
    "origin_x": -4.41,
    "origin_y": -5.38,
}

# Room-to-room schematic corridors for Demo Mode map rendering
_DEMO_CORRIDORS = [
    ("hallway", "bedroom"),
    ("hallway", "study"),
    ("hallway", "hall"),
    ("hall", "portico"),
    ("hall", "kitchen"),
    ("portico", "kitchen"),
]


def _world_to_px(x: float, y: float, meta: dict[str, Any]) -> tuple[int, int]:
    px = int(round((x - meta["origin_x"]) / meta["resolution"]))
    py = int(round(meta["height"] - 1 - (y - meta["origin_y"]) / meta["resolution"]))
    return px, py


def _render_demo_map_png() -> bytes:
    """Render a clean dark-theme schematic of the house floorplan for Demo Mode."""
    w, h = DEFAULT_MAP_META["width"], DEFAULT_MAP_META["height"]
    img = Image.new("RGB", (w, h), (9, 12, 18))
    draw = ImageDraw.Draw(img)

    room_map = {r["id"]: r for r in DEFAULT_ROOMS}

    # Draw corridors first (outer walls then floor)
    for a_id, b_id in _DEMO_CORRIDORS:
        a, b = room_map[a_id], room_map[b_id]
        p1 = _world_to_px(a["x"], a["y"], DEFAULT_MAP_META)
        p2 = _world_to_px(b["x"], b["y"], DEFAULT_MAP_META)
        draw.line([p1, p2], fill=(100, 116, 139), width=22)

    # Room boxes (walls)
    for r in DEFAULT_ROOMS:
        cx, cy = _world_to_px(r["x"], r["y"], DEFAULT_MAP_META)
        draw.rounded_rectangle((cx - 24, cy - 18, cx + 24, cy + 18), radius=6, fill=(100, 116, 139))

    # Inner floor overlay
    for a_id, b_id in _DEMO_CORRIDORS:
        a, b = room_map[a_id], room_map[b_id]
        p1 = _world_to_px(a["x"], a["y"], DEFAULT_MAP_META)
        p2 = _world_to_px(b["x"], b["y"], DEFAULT_MAP_META)
        draw.line([p1, p2], fill=(30, 41, 59), width=16)

    for r in DEFAULT_ROOMS:
        cx, cy = _world_to_px(r["x"], r["y"], DEFAULT_MAP_META)
        draw.rounded_rectangle((cx - 21, cy - 15, cx + 21, cy + 15), radius=4, fill=(30, 41, 59))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class _DemoSimulator:
    """Interactive TrackMate state machine for testing without the live robot."""

    def __init__(self) -> None:
        self.rooms = {r["id"]: r for r in DEFAULT_ROOMS}
        self.x = 2.0  # Start parked in study
        self.y = 0.6
        self.yaw = 0.0
        self.linear_x = 0.0
        self.angular_z = 0.0
        self.battery_mv = 8070  # ~78%
        self.nav_state = "idle"
        self.target_room: str | None = None
        self.recoveries = 0
        self.exploring = False
        self.localizing_until: float = 0.0
        self.forced_mood: str | None = None
        self._last_tick = time.monotonic()
        self._state_changed_at = self._last_tick
        self._demo_map_png: bytes | None = None

    def _nearest_room(self) -> tuple[str, float]:
        best_id = "study"
        best_dist = float("inf")
        for r_id, r in self.rooms.items():
            d = math.hypot(self.x - r["x"], self.y - r["y"])
            if d < best_dist:
                best_dist = d
                best_id = r_id
        return best_id, round(best_dist, 2)

    def _step(self) -> None:
        now = time.monotonic()
        dt = max(0.0, min(2.0, now - self._last_tick))
        self._last_tick = now

        if self.nav_state == "navigating" and self.target_room in self.rooms:
            tgt = self.rooms[self.target_room]
            dx = tgt["x"] - self.x
            dy = tgt["y"] - self.y
            dist = math.hypot(dx, dy)
            speed = 0.65  # brisk demo speed (m/s)
            if dist <= 0.12 or dist <= speed * dt:
                self.x = tgt["x"]
                self.y = tgt["y"]
                self.linear_x = 0.0
                self.angular_z = 0.0
                self.nav_state = "arrived"
                self._state_changed_at = now
            else:
                desired_yaw = math.atan2(dy, dx)
                diff = math.atan2(math.sin(desired_yaw - self.yaw), math.cos(desired_yaw - self.yaw))
                self.angular_z = max(-0.45, min(0.45, diff * 1.4))
                self.yaw = desired_yaw
                self.linear_x = 0.18
                step_d = speed * dt
                self.x += (dx / dist) * step_d
                self.y += (dy / dist) * step_d
                # Gentle simulated battery draw while driving
                self.battery_mv = max(7050, int(self.battery_mv - dt * 2))
        elif self.exploring:
            # Gentle figure-eight patrol around central hallway
            t = now * 0.45
            nx = 1.4 * math.sin(t)
            ny = 1.2 * math.sin(t * 2.0)
            self.angular_z = 0.35 * math.cos(t * 2.0)
            self.linear_x = 0.16
            self.yaw = math.atan2(ny - self.y, nx - self.x)
            self.x, self.y = nx, ny
        else:
            self.linear_x = 0.0
            self.angular_z = 0.0
            if self.nav_state in ("arrived", "stopped") and (now - self._state_changed_at) > 8.0:
                self.nav_state = "idle"
                self.target_room = None

    def go_to_room(self, room_id: str) -> dict[str, Any]:
        key = room_id.strip().lower()
        if key not in self.rooms:
            raise KeyError(f"Unknown room '{room_id}'")
        self._step()
        self.forced_mood = None
        self.exploring = False
        self.target_room = key
        self.nav_state = "navigating"
        self.recoveries = 0
        self._state_changed_at = time.monotonic()
        return {"ok": True, "room": key, "message": f"Demo: heading to {self.rooms[key]['name']}"}

    def stop(self) -> dict[str, Any]:
        self._step()
        self.forced_mood = None
        self.exploring = False
        self.nav_state = "stopped"
        self.target_room = None
        self.linear_x = 0.0
        self.angular_z = 0.0
        self._state_changed_at = time.monotonic()
        return {"ok": True, "message": "Demo: E-STOP triggered"}

    def set_explore(self, start: bool) -> dict[str, Any]:
        self._step()
        self.forced_mood = None
        self.exploring = start
        self.nav_state = "idle"
        self.target_room = None
        self._state_changed_at = time.monotonic()
        return {"ok": True, "exploring": start, "message": "Demo: exploring" if start else "Demo: stopped"}

    def localize(self) -> dict[str, Any]:
        self._step()
        self.forced_mood = None
        self.exploring = False
        self.nav_state = "idle"
        self.target_room = None
        self.localizing_until = time.monotonic() + 4.0
        return {"ok": True, "message": "Demo: finding my room..."}

    def set_mood_preset(self, mood: str | None) -> None:
        self._step()
        self.forced_mood = mood
        if mood == "sleepy":
            self.battery_mv = 7110  # ~14%
            self.nav_state = "idle"
            self.exploring = False
        elif mood == "recovering":
            self.nav_state = "navigating"
            self.target_room = self.target_room or "kitchen"
            self.recoveries += 1
        elif mood == "exploring":
            self.exploring = True
        elif mood == "idle":
            self.battery_mv = 8070
            self.nav_state = "idle"
            self.exploring = False
            self.target_room = None

    def status(self) -> dict[str, Any]:
        self._step()
        room_id, room_dist = self._nearest_room()
        room_label = self.rooms[room_id]["name"]
        target_label = self.rooms[self.target_room]["name"] if self.target_room in self.rooms else None
        pct = max(0, min(100, int(round((self.battery_mv - 6900) / 1500.0 * 100.0))))
        low_battery = pct < 20

        dist_rem: float | None = None
        if self.nav_state == "navigating" and self.target_room in self.rooms:
            tgt = self.rooms[self.target_room]
            dist_rem = round(math.hypot(tgt["x"] - self.x, tgt["y"] - self.y), 2)

        localizing = time.monotonic() < self.localizing_until
        if localizing:
            self.yaw += 0.35
            self.angular_z = 0.42
        elif self.localizing_until > 0.0:
            self.localizing_until = 0.0
            self.nav_state = "localized"
            self._state_changed_at = time.monotonic()

        moving = localizing or self.nav_state == "navigating" or self.exploring

        if localizing:
            mood = "exploring"
            status_text = "Finding my room..."
        elif self.forced_mood == "recovering":
            mood = "recovering"
            status_text = f"Rerouting to {target_label}..." if target_label else "Rerouting..."
            moving = True
        elif self.exploring:
            mood = "exploring"
            status_text = "Exploring the house..."
        elif self.nav_state == "navigating":
            mood = "navigating"
            status_text = f"Heading to {target_label} · {dist_rem:.1f} m" if dist_rem is not None else f"Heading to {target_label}..."
        elif self.nav_state == "localized":
            mood = "arrived"
            status_text = f"Found myself in {room_label}!"
        elif self.nav_state == "arrived":
            mood = "arrived"
            status_text = f"Arrived at {target_label}!" if target_label else "Arrived!"
        elif self.nav_state == "stopped":
            mood = "idle"
            status_text = "Stopped"
        elif low_battery:
            mood = "sleepy"
            status_text = f"Charge me · {self.battery_mv / 1000.0:.2f} V"
        else:
            mood = "idle"
            status_text = f"In {room_label}"

        return {
            "online": True,
            "demo": True,
            "battery_mv": self.battery_mv,
            "battery_v": round(self.battery_mv / 1000.0, 2),
            "battery_pct": pct,
            "low_battery": low_battery,
            "room": room_id,
            "room_label": room_label,
            "room_distance": room_dist,
            "pose": {
                "x": round(self.x, 3),
                "y": round(self.y, 3),
                "yaw": round(self.yaw, 3),
                "known": True,
            },
            "velocity": {
                "linear_x": round(self.linear_x, 3),
                "angular_z": round(self.angular_z, 3),
            },
            "moving": moving,
            "nav_state": self.nav_state,
            "target_room": self.target_room,
            "target_label": target_label,
            "distance_remaining": dist_rem,
            "recoveries": self.recoveries,
            "exploring": self.exploring,
            "mood": mood,
            "status_text": status_text,
            "map_meta": DEFAULT_MAP_META,
            "timestamp": time.time(),
        }

    def map_png(self) -> bytes:
        if self._demo_map_png is None:
            self._demo_map_png = _render_demo_map_png()
        return self._demo_map_png


class TrackMateService:
    """Proxies TrackMate's HTTP bridge with offline backoff and optional Demo Mode."""

    OFFLINE_BACKOFF_SEC = 5.0

    def __init__(self, store: ConfigStore) -> None:
        self.store = store
        self._demo = _DemoSimulator()
        self._demo_override: bool | None = None
        self._cached_status: dict[str, Any] | None = None
        self._cached_at: float = 0.0
        self._last_online: bool = False
        self._cached_rooms: dict[str, Any] | None = None
        self._cached_map_png: bytes | None = None

    def is_demo_active(self) -> bool:
        if self._demo_override is not None:
            return self._demo_override
        return bool(self.store.get().trackmate.demo_mode)

    def set_demo(self, enabled: bool, mood: str | None = None) -> dict[str, Any]:
        self._demo_override = enabled
        if enabled and mood is not None:
            self._demo.set_mood_preset(mood)
        self._cached_status = None
        self._cached_at = 0.0
        return {"demo": enabled, "status": self._demo.status() if enabled else self._offline_payload()}

    def _offline_payload(self) -> dict[str, Any]:
        return {
            "online": False,
            "demo": False,
            "battery_mv": None,
            "battery_v": None,
            "battery_pct": None,
            "low_battery": False,
            "room": None,
            "room_label": "Offline",
            "room_distance": None,
            "pose": {"x": 0.0, "y": 0.0, "yaw": 0.0, "known": False},
            "velocity": {"linear_x": 0.0, "angular_z": 0.0},
            "moving": False,
            "nav_state": "offline",
            "target_room": None,
            "target_label": None,
            "distance_remaining": None,
            "recoveries": 0,
            "exploring": False,
            "mood": "offline",
            "status_text": "TrackMate is offline",
            "map_meta": DEFAULT_MAP_META,
            "timestamp": time.time(),
        }

    async def get_status(self, force: bool = False) -> dict[str, Any]:
        cfg = self.store.get().trackmate
        if not cfg.enabled:
            return self._offline_payload()
        if self.is_demo_active():
            return self._demo.status()

        now = time.monotonic()
        ttl = cfg.poll_interval_seconds if self._last_online else self.OFFLINE_BACKOFF_SEC
        if not force and self._cached_status is not None and (now - self._cached_at) < ttl:
            return self._cached_status

        base = cfg.base_url.rstrip("/")
        if not base:
            payload = self._offline_payload()
            self._cached_status = payload
            self._cached_at = now
            self._last_online = False
            return payload

        try:
            async with httpx.AsyncClient(timeout=1.2) as client:
                resp = await client.get(f"{base}/api/status")
                resp.raise_for_status()
                payload = resp.json()
                payload["online"] = True
                payload["demo"] = False
                self._cached_status = payload
                self._cached_at = now
                self._last_online = True
                return payload
        except Exception:
            payload = self._offline_payload()
            self._cached_status = payload
            self._cached_at = now
            self._last_online = False
            return payload

    async def get_rooms(self) -> dict[str, Any]:
        if self.is_demo_active():
            return {"rooms": DEFAULT_ROOMS, "aliases": {"home": "hallway"}, "map_meta": DEFAULT_MAP_META, "demo": True}

        cfg = self.store.get().trackmate
        base = cfg.base_url.rstrip("/")
        if base:
            try:
                async with httpx.AsyncClient(timeout=1.5) as client:
                    resp = await client.get(f"{base}/api/rooms")
                    if resp.status_code == 200:
                        data = resp.json()
                        self._cached_rooms = data
                        return data
            except Exception:
                pass

        if self._cached_rooms is not None:
            return self._cached_rooms
        return {"rooms": DEFAULT_ROOMS, "aliases": {"home": "hallway"}, "map_meta": DEFAULT_MAP_META}

    async def get_map_png(self) -> bytes:
        if self.is_demo_active():
            return self._demo.map_png()

        cfg = self.store.get().trackmate
        base = cfg.base_url.rstrip("/")
        if base:
            try:
                async with httpx.AsyncClient(timeout=2.5) as client:
                    resp = await client.get(f"{base}/api/map.png")
                    if resp.status_code == 200 and resp.content:
                        self._cached_map_png = resp.content
                        return resp.content
            except Exception:
                pass

        if self._cached_map_png is not None:
            return self._cached_map_png
        return self._demo.map_png()

    async def go_to_room(self, room_id: str) -> dict[str, Any]:
        if self.is_demo_active():
            return self._demo.go_to_room(room_id)

        cfg = self.store.get().trackmate
        base = cfg.base_url.rstrip("/")
        if not base:
            raise ConnectionError("TrackMate URL is not configured")

        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.post(f"{base}/api/go/{room_id}")
            if resp.status_code == 404:
                raise KeyError(f"Unknown room '{room_id}'")
            resp.raise_for_status()
            self._cached_at = 0.0
            return resp.json()

    async def stop(self) -> dict[str, Any]:
        if self.is_demo_active():
            self._demo.localizing_until = 0.0
            return self._demo.stop()

        cfg = self.store.get().trackmate
        base = cfg.base_url.rstrip("/")
        if not base:
            raise ConnectionError("TrackMate URL is not configured")

        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(f"{base}/api/stop")
            resp.raise_for_status()
            self._cached_at = 0.0
            return resp.json()

    async def localize(self) -> dict[str, Any]:
        if self.is_demo_active():
            return self._demo.localize()

        cfg = self.store.get().trackmate
        base = cfg.base_url.rstrip("/")
        if not base:
            raise ConnectionError("TrackMate URL is not configured")

        async with httpx.AsyncClient(timeout=4.0) as client:
            resp = await client.post(f"{base}/api/localize")
            resp.raise_for_status()
            self._cached_at = 0.0
            return resp.json()

    async def explore(self, action: str) -> dict[str, Any]:
        if action not in ("start", "stop"):
            raise ValueError("Action must be 'start' or 'stop'")
        if self.is_demo_active():
            return self._demo.set_explore(action == "start")

        cfg = self.store.get().trackmate
        base = cfg.base_url.rstrip("/")
        if not base:
            raise ConnectionError("TrackMate URL is not configured")

        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(f"{base}/api/explore/{action}")
            resp.raise_for_status()
            self._cached_at = 0.0
            return resp.json()
