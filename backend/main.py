"""Main FastAPI entrypoint for rasp-display."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import BASE_DIR
from backend.routers import dashboard, photos, settings, smarthome, trackmate

FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="rasp-display", version="0.1.0")

app.include_router(photos.router)
app.include_router(dashboard.router)
app.include_router(smarthome.router)
app.include_router(trackmate.router)
app.include_router(settings.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "rasp-display"}


if (FRONTEND_DIR / "css").exists():
    app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")
if (FRONTEND_DIR / "js").exists():
    app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(
        path=FRONTEND_DIR / "index.html",
        headers={"Cache-Control": "no-cache"},
    )
