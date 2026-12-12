import logging

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HomeWizardLiteApi, HomeWizardLiteAuthError
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SWITCH]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Integration aus ConfigEntry laden."""
    session = async_get_clientsession(hass)
    api = HomeWizardLiteApi(
        session,
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    try:
        await api.async_login()
    except HomeWizardLiteAuthError as err:
        raise ConfigEntryAuthFailed("Ungültige HomeWizard Lite Zugangsdaten") from err
    except (aiohttp.ClientError, TimeoutError) as err:
        _LOGGER.warning(
            "HomeWizard Cloud connection error during setup: %s (%s)",
            type(err).__name__,
            err,
        )
        raise ConfigEntryNotReady(f"HomeWizard Cloud nicht erreichbar: {err}") from err

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = api

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Integration entladen."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok
