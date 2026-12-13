"""Automated API and photo pipeline tests for rasp-display."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from backend.config import ConfigStore
from backend.main import app
from backend.routers import dashboard as dashboard_router
from backend.routers import photos as photos_router
from backend.routers import settings as settings_router
from backend.routers import smarthome as smarthome_router
from backend.routers import trackmate as trackmate_router
from backend.services.photos import PhotoService
from backend.services.smarthome import SmartHomeService
from backend.services.trackmate import TrackMateService


def _setup_isolated_store(tmp_path: Path) -> tuple[ConfigStore, Path]:
    photo_dir = tmp_path / "frame"
    photo_dir.mkdir()
    # Create two sample images
    Image.new("RGB", (1200, 800), color=(28, 84, 140)).save(photo_dir / "ocean.jpg", "JPEG")
    Image.new("RGB", (600, 900), color=(190, 95, 55)).save(photo_dir / "sunset.png", "PNG")

    cfg_path = tmp_path / "config.json"
    store = ConfigStore(path=cfg_path)
    store.update({"photos": {"directory": str(photo_dir)}})

    # Wire isolated store into routers
    settings_router.config_store = store
    photos_router.config_store = store
    photos_router.photo_service = PhotoService(store)
    dashboard_router.config_store = store
    dashboard_router.photo_service = photos_router.photo_service
    smarthome_router.config_store = store
    smarthome_router.smarthome_service = SmartHomeService(store)
    trackmate_router.config_store = store
    trackmate_router.trackmate_service = TrackMateService(store, cache_path=tmp_path / "trackmate_meta.json")
    return store, photo_dir


def test_health_and_frontend(tmp_path: Path) -> None:
    _setup_isolated_store(tmp_path)
    client = TestClient(app)

    assert client.get("/api/health").json()["status"] == "ok"

    index = client.get("/")
    assert index.status_code == 200
    assert "rasp-display" in index.text

    assert client.get("/css/app.css").status_code == 200
    assert client.get("/js/app.js").status_code == 200


def test_photos_list_and_resized_image(tmp_path: Path) -> None:
    _setup_isolated_store(tmp_path)
    client = TestClient(app)

    res = client.get("/api/photos")
    assert res.status_code == 200
    data = res.json()
    assert data["count"] == 2
    photo_id = data["photos"][0]["id"]

    img_res = client.get(f"/api/photos/image/{photo_id}?w=480&h=320")
    assert img_res.status_code == 200
    assert img_res.headers["content-type"].startswith("image/")

    assert client.get("/api/photos/image/nonexistent").status_code == 404


def test_settings_patch_and_persistence(tmp_path: Path) -> None:
    store, _ = _setup_isolated_store(tmp_path)
    client = TestClient(app)

    res = client.patch(
        "/api/settings",
        json={"display": {"brightness": 75}, "photos": {"interval_seconds": 20}},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["display"]["brightness"] == 75
    assert body["photos"]["interval_seconds"] == 20

    # Reload from disk to confirm persistence
    reloaded = ConfigStore(path=store.path).get()
    assert reloaded.display.brightness == 75
    assert reloaded.photos.interval_seconds == 20


def test_smarthome_list_and_toggle(tmp_path: Path) -> None:
    _setup_isolated_store(tmp_path)
    client = TestClient(app)

    res = client.get("/api/smarthome/devices")
    assert res.status_code == 200
    devices = res.json()["devices"]
    assert len(devices) >= 4
    first = devices[0]

    toggle = client.post(
        f"/api/smarthome/devices/{first['id']}/toggle",
        json={"state": not first["state"]},
    )
    assert toggle.status_code == 200
    assert toggle.json()["state"] is (not first["state"])

    assert client.post("/api/smarthome/devices/missing/toggle").status_code == 404


def test_system_endpoint(tmp_path: Path) -> None:
    _setup_isolated_store(tmp_path)
    client = TestClient(app)

    res = client.get("/api/dashboard/system")
    assert res.status_code == 200
    body = res.json()
    assert body["photo_count"] == 2
    assert "hostname" in body


def test_trackmate_demo_flow_and_map(tmp_path: Path) -> None:
    store, _ = _setup_isolated_store(tmp_path)
    # Point at empty base_url so real mode immediately reports offline cleanly
    store.update({"trackmate": {"base_url": "", "demo_mode": False}})
    client = TestClient(app)

    offline = client.get("/api/trackmate/status")
    assert offline.status_code == 200
    assert offline.json()["online"] is False
    assert offline.json()["mood"] == "offline"

    # Toggle Demo Mode on
    demo_on = client.post("/api/trackmate/demo", json={"enabled": True})
    assert demo_on.status_code == 200
    assert demo_on.json()["demo"] is True

    st = client.get("/api/trackmate/status").json()
    assert st["online"] is True
    assert st["demo"] is True
    assert st["room"] == "study"
    assert st["mood"] == "idle"

    rooms_res = client.get("/api/trackmate/rooms")
    assert rooms_res.status_code == 200
    room_ids = [r["id"] for r in rooms_res.json()["rooms"]]
    assert {"hallway", "bedroom", "study", "hall", "portico", "kitchen"}.issubset(set(room_ids))

    # Send TrackMate to kitchen
    go_res = client.post("/api/trackmate/go/kitchen")
    assert go_res.status_code == 200
    assert go_res.json()["room"] == "kitchen"

    moving = client.get("/api/trackmate/status").json()
    assert moving["moving"] is True
    assert moving["mood"] == "navigating"
    assert moving["target_room"] == "kitchen"

    # Unknown room -> 404
    assert client.post("/api/trackmate/go/garage").status_code == 404

    # E-STOP
    stop_res = client.post("/api/trackmate/stop")
    assert stop_res.status_code == 200
    stopped = client.get("/api/trackmate/status").json()
    assert stopped["moving"] is False

    # Find Me global localization in Demo Mode
    loc_res = client.post("/api/trackmate/localize")
    assert loc_res.status_code == 200
    loc_st = client.get("/api/trackmate/status").json()
    assert loc_st["moving"] is True
    assert loc_st["mood"] == "exploring"
    client.post("/api/trackmate/stop")

    # Map PNG endpoint returns a valid PNG
    map_res = client.get("/api/trackmate/map.png")
    assert map_res.status_code == 200
    assert map_res.headers["content-type"] == "image/png"
    assert map_res.content.startswith(b"\x89PNG\r\n\x1a\n")

    # TrackMate JS view asset is served
    assert client.get("/js/views/trackmate.js").status_code == 200


def test_trackmate_cached_rooms_sync_to_demo(tmp_path: Path) -> None:
    store, _ = _setup_isolated_store(tmp_path)
    cache_file = tmp_path / "trackmate_meta.json"
    svc = TrackMateService(store, cache_path=cache_file)

    # Simulate receiving updated rooms/map_meta from live TrackMate
    custom_rooms = [
        {"id": "lounge", "name": "Lounge", "x": 1.0, "y": 1.0, "yaw": 0.0, "description": "Main lounge"},
        {"id": "balcony", "name": "Balcony", "x": -1.5, "y": 2.0, "yaw": 0.0, "description": "South balcony"},
    ]
    custom_meta = {"width": 120, "height": 100, "resolution": 0.05, "origin_x": -3.0, "origin_y": -2.5}
    svc._persist_meta(rooms=custom_rooms, aliases={"main": "lounge"}, map_meta=custom_meta)
    assert cache_file.exists()

    # Reload service from disk and verify Demo Mode uses the synced live rooms (no drift)
    svc2 = TrackMateService(store, cache_path=cache_file)
    svc2.set_demo(True)
    res = svc2._demo.go_to_room("balcony")
    assert res["room"] == "balcony"
    assert svc2._demo.map_meta["width"] == 120
    assert svc2._demo.map_png().startswith(b"\x89PNG\r\n\x1a\n")


def test_trackmate_token_masking_and_headers(tmp_path: Path) -> None:
    store, _ = _setup_isolated_store(tmp_path)
    client = TestClient(app)

    res = client.patch("/api/settings", json={"trackmate": {"api_token": "s3cr3t-token"}})
    assert res.status_code == 200
    assert res.json()["trackmate"]["api_token"] == "********"
    assert store.get().trackmate.api_token == "s3cr3t-token"

    # Patching back the masked placeholder must not overwrite the real token
    res2 = client.patch("/api/settings", json={"trackmate": {"api_token": "********"}})
    assert res2.status_code == 200
    assert store.get().trackmate.api_token == "s3cr3t-token"

    svc = TrackMateService(store, cache_path=tmp_path / "tm.json")
    assert svc._auth_headers("s3cr3t-token") == {"Authorization": "Bearer s3cr3t-token"}
    assert svc._auth_headers("") == {}
