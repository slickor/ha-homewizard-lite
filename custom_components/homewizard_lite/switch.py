import logging

import aiohttp
from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import HomeWizardLiteApi, HomeWizardLiteAuthError
from .const import DEFAULT_NAME, DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Alle Schalter aus der HomeWizard Cloud anlegen."""
    api: HomeWizardLiteApi = (
        getattr(entry, "runtime_data", None) or hass.data[DOMAIN][entry.entry_id]
    )
    try:
        plugs = await api.async_get_plugs()
    except HomeWizardLiteAuthError as err:
        raise ConfigEntryAuthFailed("Ungültige HomeWizard Lite Zugangsdaten") from err
    except (aiohttp.ClientError, TimeoutError) as err:
        _LOGGER.warning(
            "HomeWizard Cloud connection error while fetching plugs: %s (%s)",
            type(err).__name__,
            err,
        )
        raise ConfigEntryNotReady(f"HomeWizard Cloud nicht erreichbar: {err}") from err

    entities = []
    for index, plug in enumerate(plugs, start=1):
        plug_id = plug["id"]
        plug_name = plug.get("name") or (
            DEFAULT_NAME if len(plugs) == 1 else f"{DEFAULT_NAME}_{index}"
        )
        for device in plug.get("devices", []):
            entities.append(
                HomeWizardLiteSwitch(
                    api=api,
                    plug_id=plug_id,
                    plug_name=plug_name,
                    device_id=device["id"],
                    device_name=device.get("name", "Switch"),
                    device_type=device.get("typeName", "switch"),
                )
            )

    async_add_entities(entities)


class HomeWizardLiteSwitch(SwitchEntity):
    """Einzelner HomeWizard-Lite-Schalter."""

    _attr_assumed_state = True
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.OUTLET
    _attr_available = True

    def __init__(
        self,
        api: HomeWizardLiteApi,
        plug_id: str,
        plug_name: str,
        device_id: str,
        device_name: str,
        device_type: str,
    ) -> None:
        self._api = api
        self._plug_id = plug_id
        self._plug_name = plug_name
        self._device_id = device_id
        self._attr_name = device_name
        self._attr_unique_id = f"{plug_id}_{device_id}"
        self._attr_is_on = False
        self._device_type = device_type
        self._attr_extra_state_attributes = {
            "plug_id": plug_id,
            "device_type": device_type,
        }

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self._plug_id)},
            "name": self._plug_name,
            "manufacturer": "HomeWizard",
            "model": "Smartplug Lite",
        }

    async def async_turn_on(self, **kwargs) -> None:
        try:
            await self._api.async_switch(self._plug_id, self._device_id, True)
        except Exception:
            self._attr_available = False
            self.async_write_ha_state()
            raise
        self._attr_available = True
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        try:
            await self._api.async_switch(self._plug_id, self._device_id, False)
        except Exception:
            self._attr_available = False
            self.async_write_ha_state()
            raise
        self._attr_available = True
        self._attr_is_on = False
        self.async_write_ha_state()
