"""Smart Home / IoT control panel API routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.config import config_store
from backend.services.smarthome import SmartHomeService

router = APIRouter(prefix="/api/smarthome", tags=["smarthome"])
smarthome_service = SmartHomeService(config_store)


class TogglePayload(BaseModel):
    state: bool | None = None


@router.get("/devices")
async def list_devices() -> dict:
    return await smarthome_service.list_devices()


@router.post("/devices/{device_id}/toggle")
async def toggle_device(device_id: str, payload: TogglePayload | None = None) -> dict:
    desired = payload.state if payload is not None else None
    try:
        return await smarthome_service.toggle_device(device_id, desired_state=desired)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
