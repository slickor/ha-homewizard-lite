import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HomeWizardLiteApi, HomeWizardLiteAuthError
from .const import DEFAULT_NAME, DOMAIN

PASSWORD_SELECTOR = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)


class HomeWizardLiteConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """UI-Einrichtung für HomeWizard Lite."""

    VERSION = 1

    async def _async_validate_credentials(
        self, username: str, password: str
    ) -> dict[str, str]:
        """Validate credentials against the HomeWizard Cloud."""
        errors: dict[str, str] = {}
        session = async_get_clientsession(self.hass)
        api = HomeWizardLiteApi(session, username, password)
        try:
            await api.async_login()
        except HomeWizardLiteAuthError:
            errors["base"] = "invalid_auth"
        except Exception:
            errors["base"] = "cannot_connect"
        return errors

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = await self._async_validate_credentials(
                user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
            )
            if not errors:
                await self.async_set_unique_id(user_input[CONF_USERNAME].lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=DEFAULT_NAME,
                    data=user_input,
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_USERNAME): str,
                vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data):
        """Handle reauthentication when credentials become invalid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        """Prompt user for updated password during reauthentication."""
        reauth_entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            username = reauth_entry.data[CONF_USERNAME]
            errors = await self._async_validate_credentials(
                username, user_input[CONF_PASSWORD]
            )
            if not errors:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )

        schema = vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
            description_placeholders={CONF_USERNAME: reauth_entry.data[CONF_USERNAME]},
        )
