"""Info dashboard API routes (weather, RSS feeds, Pi system stats)."""

from __future__ import annotations

from fastapi import APIRouter

from backend.config import config_store
from backend.routers.photos import photo_service
from backend.services.feeds import FeedService
from backend.services.system import get_system_stats
from backend.services.weather import WeatherService

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])
weather_service = WeatherService(config_store)
feed_service = FeedService(config_store)


@router.get("/weather")
async def get_weather() -> dict:
    return await weather_service.get_weather()


@router.get("/feeds")
async def get_feeds() -> dict:
    return await feed_service.get_feeds()


@router.get("/system")
def get_system() -> dict:
    photo_dir, entries = photo_service.list_photos()
    return get_system_stats(photo_dir, len(entries))
