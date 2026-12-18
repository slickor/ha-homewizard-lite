"""Diagnostics support for HomeWizard Lite."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .const import DOMAIN

TO_REDACT = {CONF_PASSWORD, CONF_USERNAME}


def _sanitize_plugs(plugs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return a sanitized copy of plugs with IDs masked."""
    sanitized: list[dict[str, Any]] = []
    for plug_index, plug in enumerate(plugs, start=1):
        devices = []
        for dev_index, device in enumerate(plug.get("devices", []), start=1):
            devices.append(
                {
                    "id": f"dev_{dev_index}",
                    "name": device.get("name"),
                    "typeName": device.get("typeName"),
                }
            )
        sanitized.append(
            {
                "id": f"plug_{plug_index}",
                "name": plug.get("name"),
                "devices": devices,
            }
        )
    return sanitized


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry with sensitive fields redacted."""
    api = getattr(entry, "runtime_data", None) or hass.data.get(DOMAIN, {}).get(
        entry.entry_id
    )
    diagnostics: dict[str, Any] = {
        "entry": async_redact_data(entry.data, TO_REDACT),
        "options": dict(entry.options),
        "has_session_token": bool(api and api._session_token),
    }

    if api is not None:
        try:
            plugs = await api.async_get_plugs()
            diagnostics["plugs"] = _sanitize_plugs(plugs)
        except Exception as err:
            diagnostics["plugs_error"] = f"{type(err).__name__}: {err}"

    return diagnostics
