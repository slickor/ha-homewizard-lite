"""Unit tests for HomeWizard Lite setup, unload, and switch entities."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from homeassistant.components.switch import SwitchDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from custom_components.homewizard_lite import async_setup_entry, async_unload_entry
from custom_components.homewizard_lite.api import HomeWizardLiteAuthError
from custom_components.homewizard_lite.const import DEFAULT_NAME, DOMAIN
from custom_components.homewizard_lite.switch import (
    HomeWizardLiteSwitch,
    async_setup_entry as async_setup_switch_entry,
)


async def test_integration_setup_and_unload() -> None:
    """async_setup_entry logs in, stores API, forwards switch platform, and unload cleans up."""
    hass = HomeAssistant()
    entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
    )

    with patch(
        "custom_components.homewizard_lite.HomeWizardLiteApi.async_login",
        new=AsyncMock(return_value="tok"),
    ) as mock_login:
        assert await async_setup_entry(hass, entry) is True

    mock_login.assert_awaited_once()
    assert entry.entry_id in hass.data[DOMAIN]
    hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(
        entry, [Platform.SWITCH]
    )

    assert await async_unload_entry(hass, entry) is True
    assert entry.entry_id not in hass.data[DOMAIN]
    hass.config_entries.async_unload_platforms.assert_awaited_once_with(
        entry, [Platform.SWITCH]
    )


async def test_switch_setup_single_plug() -> None:
    """Single plug uses DEFAULT_NAME as device name and creates entities for its devices."""
    hass = HomeAssistant()
    entry = ConfigEntry(entry_id="entry-1")
    api = MagicMock()
    api.async_get_plugs = AsyncMock(
        return_value=[
            {
                "id": "plug-a",
                "devices": [
                    {"id": "dev-1", "name": "Wohnzimmer", "typeName": "switch"},
                    {"id": "dev-2"},
                ],
            }
        ]
    )
    hass.data[DOMAIN] = {entry.entry_id: api}

    added: list[HomeWizardLiteSwitch] = []
    await async_setup_switch_entry(hass, entry, added.extend)

    assert len(added) == 2
    assert added[0].unique_id == "plug-a_dev-1"
    assert added[0].name == "Wohnzimmer"
    assert added[0].device_info["name"] == DEFAULT_NAME
    assert added[0].device_info["identifiers"] == {(DOMAIN, "plug-a")}
    assert added[0].assumed_state is True
    assert added[0].should_poll is False
    assert added[0].has_entity_name is True
    assert added[0].device_class == SwitchDeviceClass.OUTLET
    assert added[0].extra_state_attributes == {
        "plug_id": "plug-a",
        "device_type": "switch",
    }
    assert added[0].is_on is False
    # Fallback name when missing
    assert added[1].name == "Switch"


async def test_switch_setup_multiple_plugs_numbers_names() -> None:
    """Multiple plugs get numbered device names (DEFAULT_NAME_1, DEFAULT_NAME_2)."""
    hass = HomeAssistant()
    entry = ConfigEntry(entry_id="entry-1")
    api = MagicMock()
    api.async_get_plugs = AsyncMock(
        return_value=[
            {"id": "plug-1", "devices": [{"id": "d1", "name": "One"}]},
            {"id": "plug-2", "devices": [{"id": "d2", "name": "Two"}]},
        ]
    )
    hass.data[DOMAIN] = {entry.entry_id: api}

    added: list[HomeWizardLiteSwitch] = []
    await async_setup_switch_entry(hass, entry, added.extend)

    assert len(added) == 2
    assert added[0].device_info["name"] == f"{DEFAULT_NAME}_1"
    assert added[1].device_info["name"] == f"{DEFAULT_NAME}_2"


async def test_switch_turn_on_and_off() -> None:
    """Turning a switch on/off calls the API and updates entity state."""
    api = MagicMock()
    api.async_switch = AsyncMock()
    entity = HomeWizardLiteSwitch(
        api=api,
        plug_id="plug-1",
        plug_name=DEFAULT_NAME,
        device_id="dev-1",
        device_name="Flamingo 1",
        device_type="switch",
    )
    entity.async_write_ha_state = MagicMock()

    await entity.async_turn_on()
    api.async_switch.assert_awaited_with("plug-1", "dev-1", True)
    assert entity.is_on is True
    assert entity.async_write_ha_state.call_count == 1

    await entity.async_turn_off()
    api.async_switch.assert_awaited_with("plug-1", "dev-1", False)
    assert entity.is_on is False
    assert entity.async_write_ha_state.call_count == 2


async def test_integration_setup_raises_auth_failed() -> None:
    """HomeWizardLiteAuthError during setup raises ConfigEntryAuthFailed."""
    hass = HomeAssistant()
    entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "wrong"},
    )

    with (
        patch(
            "custom_components.homewizard_lite.HomeWizardLiteApi.async_login",
            new=AsyncMock(side_effect=HomeWizardLiteAuthError("bad")),
        ),
        pytest.raises(ConfigEntryAuthFailed),
    ):
        await async_setup_entry(hass, entry)


async def test_integration_setup_raises_not_ready_on_network_error() -> None:
    """Transient aiohttp errors during setup raise ConfigEntryNotReady."""
    hass = HomeAssistant()
    entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
    )

    with (
        patch(
            "custom_components.homewizard_lite.HomeWizardLiteApi.async_login",
            new=AsyncMock(side_effect=aiohttp.ClientError("cloud down")),
        ),
        pytest.raises(ConfigEntryNotReady),
    ):
        await async_setup_entry(hass, entry)


async def test_switch_setup_uses_plug_name_from_api() -> None:
    """When the API provides a plug name, it is used for device_info['name']."""
    hass = HomeAssistant()
    entry = ConfigEntry(entry_id="entry-1")
    api = MagicMock()
    api.async_get_plugs = AsyncMock(
        return_value=[
            {
                "id": "plug-a",
                "name": "Flur Plug",
                "devices": [{"id": "d1", "name": "Flurlicht"}],
            }
        ]
    )
    entry.runtime_data = api

    added: list[HomeWizardLiteSwitch] = []
    await async_setup_switch_entry(hass, entry, added.extend)

    assert len(added) == 1
    assert added[0].device_info["name"] == "Flur Plug"


async def test_switch_availability_on_error_and_recovery() -> None:
    """Entity becomes unavailable on switch error and recovers on success."""
    api = MagicMock()
    api.async_switch = AsyncMock(side_effect=aiohttp.ClientError("timeout"))
    entity = HomeWizardLiteSwitch(
        api=api,
        plug_id="plug-1",
        plug_name=DEFAULT_NAME,
        device_id="dev-1",
        device_name="Flamingo 1",
        device_type="switch",
    )
    entity.async_write_ha_state = MagicMock()

    with pytest.raises(aiohttp.ClientError):
        await entity.async_turn_on()
    assert entity._attr_available is False
    assert entity.async_write_ha_state.call_count == 1

    api.async_switch = AsyncMock(return_value=None)
    await entity.async_turn_on()
    assert entity._attr_available is True
    assert entity.is_on is True
    assert entity.async_write_ha_state.call_count == 2


async def test_switch_setup_raises_not_ready_on_network_error() -> None:
    """Transient aiohttp errors during switch setup raise ConfigEntryNotReady."""
    hass = HomeAssistant()
    entry = ConfigEntry(entry_id="entry-1")
    api = MagicMock()
    api.async_get_plugs = AsyncMock(side_effect=TimeoutError())
    hass.data[DOMAIN] = {entry.entry_id: api}

    with pytest.raises(ConfigEntryNotReady):
        await async_setup_switch_entry(hass, entry, lambda _: None)
