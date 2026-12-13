"""Pluggable Smart Home / IoT control service (Demo, Home Assistant, HTTP Webhooks)."""

from __future__ import annotations

from typing import Any

import httpx

from backend.config import ConfigStore, SmartHomeDeviceConfig


class SmartHomeService:
    def __init__(self, store: ConfigStore) -> None:
        self.store = store

    async def list_devices(self) -> dict[str, Any]:
        cfg = self.store.get().smarthome
        ha_url = cfg.home_assistant_url.rstrip("/")
        ha_token = cfg.home_assistant_token

        ha_states: dict[str, dict[str, Any]] = {}
        if ha_url and ha_token and any(d.type == "home_assistant" for d in cfg.devices):
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    resp = await client.get(
                        f"{ha_url}/api/states",
                        headers={"Authorization": f"Bearer {ha_token}"},
                    )
                    if resp.status_code == 200:
                        for item in resp.json():
                            ha_states[item["entity_id"]] = item
            except Exception:
                pass

        devices_out: list[dict[str, Any]] = []
        for dev in cfg.devices:
            state = dev.state
            subtitle = dev.subtitle
            if dev.type == "home_assistant" and dev.entity_id in ha_states:
                raw_state = str(ha_states[dev.entity_id].get("state", "off")).lower()
                state = raw_state in ("on", "open", "playing", "cool", "heat", "auto")
                subtitle = raw_state.capitalize()
            devices_out.append(
                {
                    "id": dev.id,
                    "name": dev.name,
                    "icon": dev.icon,
                    "type": dev.type,
                    "state": state,
                    "subtitle": subtitle or ("On" if state else "Off"),
                }
            )

        return {
            "home_assistant_connected": bool(ha_url and ha_token),
            "devices": devices_out,
        }

    async def toggle_device(self, device_id: str, desired_state: bool | None = None) -> dict[str, Any]:
        cfg = self.store.get()
        devices = cfg.smarthome.devices
        target_idx: int | None = None
        for idx, dev in enumerate(devices):
            if dev.id == device_id:
                target_idx = idx
                break
        if target_idx is None:
            raise KeyError(f"Unknown device: {device_id}")

        dev = devices[target_idx]
        new_state = (not dev.state) if desired_state is None else desired_state
        message = "Updated"

        if dev.type == "home_assistant":
            message = await self._toggle_home_assistant(cfg.smarthome.home_assistant_url, cfg.smarthome.home_assistant_token, dev, new_state)
        elif dev.type == "webhook":
            message = await self._trigger_webhook(dev, new_state)

        # Persist state update for demo/webhook devices
        updated_devices = [d.model_dump() for d in devices]
        updated_devices[target_idx]["state"] = new_state
        if dev.type == "demo" and dev.subtitle in ("On", "Off", ""):
            updated_devices[target_idx]["subtitle"] = "On" if new_state else "Off"
        self.store.update({"smarthome": {"devices": updated_devices}})

        return {
            "id": dev.id,
            "name": dev.name,
            "icon": dev.icon,
            "type": dev.type,
            "state": new_state,
            "subtitle": updated_devices[target_idx]["subtitle"] or ("On" if new_state else "Off"),
            "message": message,
        }

    async def _toggle_home_assistant(
        self,
        ha_url: str,
        ha_token: str,
        dev: SmartHomeDeviceConfig,
        new_state: bool,
    ) -> str:
        if not ha_url or not ha_token or not dev.entity_id:
            return "Home Assistant not configured"
        domain = dev.entity_id.split(".")[0]
        service = "turn_on" if new_state else "turn_off"
        if domain == "scene":
            service = "turn_on"
        url = f"{ha_url.rstrip('/')}/api/services/{domain}/{service}"
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {ha_token}"},
                json={"entity_id": dev.entity_id},
            )
            resp.raise_for_status()
        return f"Called {domain}.{service}"

    async def _trigger_webhook(self, dev: SmartHomeDeviceConfig, new_state: bool) -> str:
        url = dev.webhook_on if new_state else dev.webhook_off
        if not url:
            return "Webhook URL not set"
        method = (dev.webhook_method or "POST").upper()
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.request(method, url)
            resp.raise_for_status()
        return f"Webhook {resp.status_code}"
