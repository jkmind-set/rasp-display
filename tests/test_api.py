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
from backend.services.photos import PhotoService
from backend.services.smarthome import SmartHomeService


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
