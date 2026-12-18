"""Unit tests for HomeWizard Lite config flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers import selector

from custom_components.homewizard_lite.api import HomeWizardLiteAuthError
from custom_components.homewizard_lite.config_flow import (
    HomeWizardLiteConfigFlow,
    HomeWizardLiteOptionsFlow,
)
from custom_components.homewizard_lite.const import (
    CONF_SWITCH_DELAY,
    DEFAULT_NAME,
)


async def test_user_step_shows_form_initially() -> None:
    """Calling async_step_user with no input returns the user form."""
    flow = HomeWizardLiteConfigFlow()
    flow.hass = HomeAssistant()

    result = await flow.async_step_user()

    assert result["type"] == "form"
    assert result["step_id"] == "user"
    assert result["errors"] == {}
    pw_validator = next(
        val for key, val in result["data_schema"].schema.items() if key == CONF_PASSWORD
    )
    assert isinstance(pw_validator, selector.TextSelector)
    assert pw_validator.config.type == selector.TextSelectorType.PASSWORD


async def test_user_step_creates_entry_on_valid_login() -> None:
    """Valid credentials create a config entry with lowercased unique_id."""
    flow = HomeWizardLiteConfigFlow()
    flow.hass = HomeAssistant()

    user_input = {CONF_USERNAME: "User@Example.com", CONF_PASSWORD: "secret"}
    with patch(
        "custom_components.homewizard_lite.config_flow.HomeWizardLiteApi.async_login",
        new=AsyncMock(return_value="tok"),
    ):
        result = await flow.async_step_user(user_input)

    assert result["type"] == "create_entry"
    assert result["title"] == DEFAULT_NAME
    assert result["data"] == user_input
    assert flow._unique_id == "user@example.com"


async def test_user_step_invalid_auth_error() -> None:
    """HomeWizardLiteAuthError sets invalid_auth error on the form."""
    flow = HomeWizardLiteConfigFlow()
    flow.hass = HomeAssistant()

    user_input = {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "wrong"}
    with patch(
        "custom_components.homewizard_lite.config_flow.HomeWizardLiteApi.async_login",
        new=AsyncMock(side_effect=HomeWizardLiteAuthError("bad")),
    ):
        result = await flow.async_step_user(user_input)

    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_step_cannot_connect_error() -> None:
    """Network/cloud errors set cannot_connect error on the form."""
    flow = HomeWizardLiteConfigFlow()
    flow.hass = HomeAssistant()

    user_input = {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"}
    with patch(
        "custom_components.homewizard_lite.config_flow.HomeWizardLiteApi.async_login",
        new=AsyncMock(side_effect=aiohttp.ClientError("timeout")),
    ):
        result = await flow.async_step_user(user_input)

    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_step_aborts_if_already_configured() -> None:
    """Duplicate account unique_id aborts with already_configured."""
    flow = HomeWizardLiteConfigFlow()
    flow.hass = HomeAssistant()
    flow._configured_unique_ids.add("user@example.com")

    user_input = {CONF_USERNAME: "USER@example.com", CONF_PASSWORD: "secret"}
    with (
        patch(
            "custom_components.homewizard_lite.config_flow.HomeWizardLiteApi.async_login",
            new=AsyncMock(return_value="tok"),
        ),
        pytest.raises(AbortFlow, match="already_configured"),
    ):
        await flow.async_step_user(user_input)


async def test_reauth_flow_updates_password_on_valid_login() -> None:
    """Reauth flow prompts for password and updates the config entry."""
    flow = HomeWizardLiteConfigFlow()
    flow.hass = HomeAssistant()
    entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "old"},
    )
    flow._reauth_entry = entry

    form = await flow.async_step_reauth(entry.data)
    assert form["type"] == "form"
    assert form["step_id"] == "reauth_confirm"
    assert form["description_placeholders"] == {CONF_USERNAME: "user@example.com"}
    pw_validator = next(
        val for key, val in form["data_schema"].schema.items() if key == CONF_PASSWORD
    )
    assert isinstance(pw_validator, selector.TextSelector)
    assert pw_validator.config.type == selector.TextSelectorType.PASSWORD

    with patch(
        "custom_components.homewizard_lite.config_flow.HomeWizardLiteApi.async_login",
        new=AsyncMock(return_value="new-tok"),
    ):
        result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "new-secret"})

    assert result == {"type": "abort", "reason": "reauth_successful"}
    assert entry.data[CONF_PASSWORD] == "new-secret"


async def test_reauth_flow_invalid_auth() -> None:
    """Reauth flow shows invalid_auth when password is rejected."""
    flow = HomeWizardLiteConfigFlow()
    flow.hass = HomeAssistant()
    flow._reauth_entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "old"},
    )

    with patch(
        "custom_components.homewizard_lite.config_flow.HomeWizardLiteApi.async_login",
        new=AsyncMock(side_effect=HomeWizardLiteAuthError("bad")),
    ):
        result = await flow.async_step_reauth_confirm({CONF_PASSWORD: "wrong"})

    assert result["type"] == "form"
    assert result["step_id"] == "reauth_confirm"
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_step_ssl_error() -> None:
    """ClientConnectorCertificateError sets ssl_error on the form."""
    flow = HomeWizardLiteConfigFlow()
    flow.hass = HomeAssistant()

    cert_err = aiohttp.ClientConnectorCertificateError(
        MagicMock(), Exception("certificate has expired")
    )
    user_input = {CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"}
    with patch(
        "custom_components.homewizard_lite.config_flow.HomeWizardLiteApi.async_login",
        new=AsyncMock(side_effect=cert_err),
    ):
        result = await flow.async_step_user(user_input)

    assert result["type"] == "form"
    assert result["errors"] == {"base": "ssl_error"}


async def test_options_flow_updates_verify_ssl() -> None:
    """Options flow shows current verify_ssl and saves updated value."""
    entry = ConfigEntry(
        entry_id="entry-1",
        data={CONF_USERNAME: "user@example.com", CONF_PASSWORD: "secret"},
        options={CONF_VERIFY_SSL: True},
    )
    options_flow = HomeWizardLiteConfigFlow.async_get_options_flow(entry)
    assert isinstance(options_flow, HomeWizardLiteOptionsFlow)
    options_flow.config_entry = entry

    form = await options_flow.async_step_init()
    assert form["type"] == "form"
    assert form["step_id"] == "init"
    delay_validator = next(
        val
        for key, val in form["data_schema"].schema.items()
        if key == CONF_SWITCH_DELAY
    )
    assert isinstance(delay_validator, selector.NumberSelector)

    result = await options_flow.async_step_init(
        {CONF_VERIFY_SSL: False, CONF_SWITCH_DELAY: 350}
    )
    assert result == {
        "type": "create_entry",
        "title": "",
        "data": {CONF_VERIFY_SSL: False, CONF_SWITCH_DELAY: 350},
    }
