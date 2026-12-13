"""TrackMate companion robot API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from backend.config import config_store
from backend.services.trackmate import TrackMateService

router = APIRouter(prefix="/api/trackmate", tags=["trackmate"])
trackmate_service = TrackMateService(config_store)


class DemoPayload(BaseModel):
    enabled: bool
    mood: str | None = None


@router.get("/status")
async def get_status(force: bool = False) -> dict:
    return await trackmate_service.get_status(force=force)


@router.get("/rooms")
async def get_rooms() -> dict:
    return await trackmate_service.get_rooms()


@router.get("/map.png")
async def get_map_png() -> Response:
    data = await trackmate_service.get_map_png()
    return Response(
        content=data,
        media_type="image/png",
        headers={"Cache-Control": "no-cache"},
    )


@router.post("/go/{room_id}")
async def go_to_room(room_id: str) -> dict:
    try:
        return await trackmate_service.go_to_room(room_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/stop")
async def stop_robot() -> dict:
    try:
        return await trackmate_service.stop()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/localize")
async def localize_robot() -> dict:
    try:
        return await trackmate_service.localize()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/explore/{action}")
async def explore(action: str) -> dict:
    try:
        return await trackmate_service.explore(action)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/demo")
async def toggle_demo(payload: DemoPayload) -> dict:
    return trackmate_service.set_demo(payload.enabled, mood=payload.mood)
