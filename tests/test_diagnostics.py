"""Unit tests for HomeWizard Lite diagnostics."""

from __future__ import annotations

from unittest.mock import MagicMock

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from custom_components.homewizard_lite.const import DOMAIN
from custom_components.homewizard_lite.diagnostics import (
    async_get_config_entry_diagnostics,
)


async def test_diagnostics_redacts_credentials() -> None:
    """Diagnostics redacts username and password and reports token presence."""
    hass = HomeAssistant()
    entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
    )
    api = MagicMock()
    api._session_token = "tok-123"
    hass.data[DOMAIN] = {entry.entry_id: api}

    result = await async_get_config_entry_diagnostics(hass, entry)

    assert result["entry"][CONF_USERNAME] == "**REDACTED**"
    assert result["entry"][CONF_PASSWORD] == "**REDACTED**"
    assert result["has_session_token"] is True
