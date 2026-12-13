"""Open-Meteo weather service (free, no API key required) with in-memory caching."""

from __future__ import annotations

import time
from typing import Any

import httpx

from backend.config import ConfigStore

WMO_CODES: dict[int, tuple[str, str]] = {
    0: ("Clear", "sun"),
    1: ("Mainly Clear", "sun"),
    2: ("Partly Cloudy", "cloud-sun"),
    3: ("Overcast", "cloud"),
    45: ("Fog", "cloud"),
    48: ("Rime Fog", "cloud"),
    51: ("Light Drizzle", "rain"),
    53: ("Drizzle", "rain"),
    55: ("Heavy Drizzle", "rain"),
    61: ("Light Rain", "rain"),
    63: ("Rain", "rain"),
    65: ("Heavy Rain", "rain"),
    71: ("Light Snow", "snow"),
    73: ("Snow", "snow"),
    75: ("Heavy Snow", "snow"),
    80: ("Showers", "rain"),
    81: ("Mod. Showers", "rain"),
    82: ("Heavy Showers", "rain"),
    95: ("Thunderstorm", "storm"),
    96: ("Storm + Hail", "storm"),
    99: ("Severe Storm", "storm"),
}


class WeatherService:
    def __init__(self, store: ConfigStore, ttl_seconds: int = 600) -> None:
        self.store = store
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, Any] | None = None
        self._cache_key: tuple[float, float, str] | None = None
        self._cached_at: float = 0.0

    async def get_weather(self) -> dict[str, Any]:
        cfg = self.store.get().weather
        key = (cfg.latitude, cfg.longitude, cfg.units)
        now = time.time()
        if (
            self._cache is not None
            and self._cache_key == key
            and (now - self._cached_at) < self.ttl_seconds
        ):
            return self._cache

        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": cfg.latitude,
            "longitude": cfg.longitude,
            "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min",
            "temperature_unit": cfg.units,
            "timezone": "auto",
            "forecast_days": 1,
        }

        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

            current = data.get("current", {})
            daily = data.get("daily", {})
            code = int(current.get("weather_code", 0))
            condition, icon = WMO_CODES.get(code, ("Cloudy", "cloud"))
            unit_symbol = "°F" if cfg.units == "fahrenheit" else "°C"

            result = {
                "ok": True,
                "location": cfg.location_name,
                "temperature": round(float(current.get("temperature_2m", 0))),
                "humidity": int(current.get("relative_humidity_2m", 0)),
                "wind_kmh": round(float(current.get("wind_speed_10m", 0))),
                "high": round(float((daily.get("temperature_2m_max") or [0])[0])),
                "low": round(float((daily.get("temperature_2m_min") or [0])[0])),
                "condition": condition,
                "icon": icon,
                "unit": unit_symbol,
                "updated_at": now,
            }
            self._cache = result
            self._cache_key = key
            self._cached_at = now
            return result
        except Exception as exc:
            if self._cache is not None:
                stale = dict(self._cache)
                stale["stale"] = True
                return stale
            unit_symbol = "°F" if cfg.units == "fahrenheit" else "°C"
            return {
                "ok": False,
                "location": cfg.location_name,
                "temperature": None,
                "humidity": None,
                "wind_kmh": None,
                "high": None,
                "low": None,
                "condition": "Offline",
                "icon": "cloud",
                "unit": unit_symbol,
                "error": str(exc)[:100],
                "updated_at": now,
            }
