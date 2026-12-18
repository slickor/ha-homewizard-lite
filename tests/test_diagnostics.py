"""Unit tests for HomeWizard Lite diagnostics."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from custom_components.homewizard_lite.const import CONF_SWITCH_DELAY, DOMAIN
from custom_components.homewizard_lite.diagnostics import (
    async_get_config_entry_diagnostics,
)


async def test_diagnostics_redacts_credentials() -> None:
    """Diagnostics redacts username and password and reports token presence."""
    hass = HomeAssistant()
    entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
        options={CONF_SWITCH_DELAY: 300},
    )
    api = MagicMock()
    api._session_token = "tok-123"
    api.async_get_plugs = AsyncMock(
        return_value=[
            {
                "id": "real-plug-id",
                "name": "Wohnzimmer Plug",
                "devices": [
                    {
                        "id": "real-dev-id",
                        "name": "Lampe",
                        "typeName": "switch",
                    }
                ],
            }
        ]
    )
    hass.data[DOMAIN] = {entry.entry_id: api}

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result["entry"][CONF_USERNAME] == "**REDACTED**"
    assert result["entry"][CONF_PASSWORD] == "**REDACTED**"
    assert result["options"] == {CONF_SWITCH_DELAY: 300}
    assert result["has_session_token"] is True
    assert result["plugs"] == [
        {
            "id": "plug_1",
            "name": "Wohnzimmer Plug",
            "devices": [
                {
                    "id": "dev_1",
                    "name": "Lampe",
                    "typeName": "switch",
                }
            ],
        }
    ]


async def test_diagnostics_handles_plugs_fetch_error() -> None:
    """Diagnostics captures errors from async_get_plugs instead of raising."""
    hass = HomeAssistant()
    entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
    )
    api = MagicMock()
    api._session_token = "tok-123"
    api.async_get_plugs = AsyncMock(side_effect=aiohttp.ClientError("cloud down"))
    entry.runtime_data = api

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result["has_session_token"] is True
    assert "plugs" not in result
    assert "ClientError" in result["plugs_error"]
