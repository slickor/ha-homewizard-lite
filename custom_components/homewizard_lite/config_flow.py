import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HomeWizardLiteApi, HomeWizardLiteAuthError
from .const import DEFAULT_NAME, DOMAIN


class HomeWizardLiteConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """UI-Einrichtung für HomeWizard Lite."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            session = async_get_clientsession(self.hass)
            api = HomeWizardLiteApi(
                session, user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
            )
            try:
                await api.async_login()
            except HomeWizardLiteAuthError:
                errors["base"] = "invalid_auth"
            except Exception:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(user_input[CONF_USERNAME].lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=DEFAULT_NAME,
                    data=user_input,
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
