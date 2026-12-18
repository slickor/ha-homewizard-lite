import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HomeWizardLiteApi, HomeWizardLiteAuthError
from .const import (
    CONF_SWITCH_DELAY,
    DEFAULT_NAME,
    DEFAULT_SWITCH_DELAY,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    MAX_SWITCH_DELAY,
    MIN_SWITCH_DELAY,
)

PASSWORD_SELECTOR = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)
SWITCH_DELAY_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=MIN_SWITCH_DELAY,
        max=MAX_SWITCH_DELAY,
        step=50,
        mode=selector.NumberSelectorMode.SLIDER,
        unit_of_measurement="ms",
    )
)


class HomeWizardLiteConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """UI-Einrichtung für HomeWizard Lite."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Options Flow für HomeWizard Lite zurückgeben."""
        return HomeWizardLiteOptionsFlow()

    async def _async_validate_credentials(
        self,
        username: str,
        password: str,
        verify_ssl: bool = DEFAULT_VERIFY_SSL,
    ) -> dict[str, str]:
        """Validate credentials against the HomeWizard Cloud."""
        errors: dict[str, str] = {}
        session = async_get_clientsession(self.hass)
        api = HomeWizardLiteApi(session, username, password, verify_ssl=verify_ssl)
        try:
            await api.async_login()
        except HomeWizardLiteAuthError:
            errors["base"] = "invalid_auth"
        except aiohttp.ClientConnectorCertificateError:
            errors["base"] = "ssl_error"
        except Exception:
            errors["base"] = "cannot_connect"
        return errors

    async def async_step_user(self, user_input=None):
        errors: dict[str, str] = {}

        if user_input is not None:
            verify_ssl = user_input.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
            errors = await self._async_validate_credentials(
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
                verify_ssl=verify_ssl,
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
                vol.Optional(CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL): bool,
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
            verify_ssl = reauth_entry.options.get(
                CONF_VERIFY_SSL,
                reauth_entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
            )
            errors = await self._async_validate_credentials(
                username,
                user_input[CONF_PASSWORD],
                verify_ssl=verify_ssl,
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


class HomeWizardLiteOptionsFlow(config_entries.OptionsFlow):
    """Optionen für HomeWizard Lite (z. B. SSL-Zertifikatsprüfung)."""

    async def async_step_init(self, user_input=None):
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_verify_ssl = self.config_entry.options.get(
            CONF_VERIFY_SSL,
            self.config_entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
        )
        current_switch_delay = self.config_entry.options.get(
            CONF_SWITCH_DELAY,
            self.config_entry.data.get(CONF_SWITCH_DELAY, DEFAULT_SWITCH_DELAY),
        )
        schema = vol.Schema(
            {
                vol.Optional(CONF_VERIFY_SSL, default=current_verify_ssl): bool,
                vol.Optional(
                    CONF_SWITCH_DELAY, default=current_switch_delay
                ): SWITCH_DELAY_SELECTOR,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
