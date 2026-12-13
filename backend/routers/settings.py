"""Runtime settings API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from backend.config import config_store

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings() -> dict[str, Any]:
    cfg = config_store.get().model_dump()
    # Mask Home Assistant token in API responses
    if cfg.get("smarthome", {}).get("home_assistant_token"):
        cfg["smarthome"]["home_assistant_token"] = "********"
    return cfg


@router.patch("")
def update_settings(patch: dict[str, Any]) -> dict[str, Any]:
    # Never overwrite token with masked placeholder
    sh = patch.get("smarthome")
    if isinstance(sh, dict) and sh.get("home_assistant_token") == "********":
        sh.pop("home_assistant_token", None)
    try:
        updated = config_store.update(patch).model_dump()
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc
    if updated.get("smarthome", {}).get("home_assistant_token"):
        updated["smarthome"]["home_assistant_token"] = "********"
    return updated
