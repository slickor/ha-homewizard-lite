"""Diagnostics support for HomeWizard Lite."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .const import DOMAIN

TO_REDACT = {CONF_PASSWORD, CONF_USERNAME}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry with sensitive fields redacted."""
    api = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    return {
        "entry": async_redact_data(entry.data, TO_REDACT),
        "has_session_token": bool(api and api._session_token),
    }
