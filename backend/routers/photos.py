"""Photo frame API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from backend.config import config_store
from backend.services.photos import PhotoService

router = APIRouter(prefix="/api/photos", tags=["photos"])
photo_service = PhotoService(config_store)


@router.get("")
def list_photos() -> dict:
    photo_dir, entries = photo_service.list_photos()
    return {
        "directory": str(photo_dir),
        "count": len(entries),
        "sync": photo_service.get_sync_status(),
        "photos": [
            {
                "id": e.id,
                "filename": e.filename,
                "mtime": int(e.mtime),
                "url": f"/api/photos/image/{e.id}?v={int(e.mtime)}",
            }
            for e in entries
        ],
    }


@router.get("/image/{photo_id}")
def get_photo_image(
    photo_id: str,
    w: int = Query(default=960, ge=160, le=1920),
    h: int = Query(default=640, ge=120, le=1280),
) -> FileResponse:
    entry = photo_service.get_photo_by_id(photo_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Photo not found")
    img_path = photo_service.get_optimized_image_path(entry, max_width=w, max_height=h)
    return FileResponse(
        path=img_path,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.post("/sync")
def trigger_sync() -> dict:
    return photo_service.trigger_rclone_sync()


@router.get("/sync")
def get_sync_status() -> dict:
    return photo_service.get_sync_status()
