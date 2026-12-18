"""Pytest configuration and lightweight Home Assistant stubs for unit tests."""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any
from unittest.mock import AsyncMock, MagicMock


def _install_homeassistant_stubs() -> None:
    """Install minimal homeassistant module stubs when HA is not installed."""
    if "homeassistant" in sys.modules:
        return

    ha = types.ModuleType("homeassistant")
    const = types.ModuleType("homeassistant.const")
    core = types.ModuleType("homeassistant.core")
    exceptions = types.ModuleType("homeassistant.exceptions")
    config_entries = types.ModuleType("homeassistant.config_entries")
    data_entry_flow = types.ModuleType("homeassistant.data_entry_flow")
    helpers = types.ModuleType("homeassistant.helpers")
    aiohttp_client = types.ModuleType("homeassistant.helpers.aiohttp_client")
    entity_platform = types.ModuleType("homeassistant.helpers.entity_platform")
    selector_mod = types.ModuleType("homeassistant.helpers.selector")
    components = types.ModuleType("homeassistant.components")
    diagnostics_mod = types.ModuleType("homeassistant.components.diagnostics")
    switch_mod = types.ModuleType("homeassistant.components.switch")

    class Platform(StrEnum):
        SWITCH = "switch"

    const.CONF_USERNAME = "username"
    const.CONF_PASSWORD = "password"
    const.CONF_VERIFY_SSL = "verify_ssl"
    const.Platform = Platform

    class AbortFlow(Exception):
        def __init__(self, reason: str) -> None:
            super().__init__(reason)
            self.reason = reason

    data_entry_flow.AbortFlow = AbortFlow

    @dataclass
    class ConfigEntry:
        entry_id: str = "test_entry_id"
        data: dict[str, Any] = field(default_factory=dict)
        options: dict[str, Any] = field(default_factory=dict)

        def add_update_listener(self, listener: Any) -> Any:
            return lambda: None

        def async_on_unload(self, func: Any) -> None:
            pass

    class ConfigFlow:
        def __init_subclass__(cls, domain: str | None = None, **kwargs: Any) -> None:
            super().__init_subclass__(**kwargs)
            cls.domain = domain

        def __init__(self) -> None:
            self.hass: Any = None
            self._unique_id: str | None = None
            self._configured_unique_ids: set[str] = set()
            self._reauth_entry: ConfigEntry | None = None

        def _get_reauth_entry(self) -> ConfigEntry:
            assert self._reauth_entry is not None
            return self._reauth_entry

        def async_update_reload_and_abort(
            self, entry: ConfigEntry, *, data_updates: dict[str, Any]
        ) -> dict[str, Any]:
            entry.data = {**entry.data, **data_updates}
            return {"type": "abort", "reason": "reauth_successful"}

        async def async_set_unique_id(self, unique_id: str) -> None:
            self._unique_id = unique_id

        def _abort_if_unique_id_configured(self) -> None:
            if self._unique_id in self._configured_unique_ids:
                raise AbortFlow("already_configured")

        def async_create_entry(self, *, title: str, data: dict[str, Any]) -> dict[str, Any]:
            return {"type": "create_entry", "title": title, "data": data}

        def async_show_form(
            self,
            *,
            step_id: str,
            data_schema: Any = None,
            errors: dict[str, str] | None = None,
            description_placeholders: dict[str, str] | None = None,
        ) -> dict[str, Any]:
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "errors": errors or {},
                "description_placeholders": description_placeholders or {},
            }

    class OptionsFlow:
        def __init__(self) -> None:
            self.config_entry: ConfigEntry | None = None

        def async_create_entry(self, *, title: str, data: dict[str, Any]) -> dict[str, Any]:
            return {"type": "create_entry", "title": title, "data": data}

        def async_show_form(
            self,
            *,
            step_id: str,
            data_schema: Any = None,
            errors: dict[str, str] | None = None,
        ) -> dict[str, Any]:
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "errors": errors or {},
            }

    config_entries.ConfigEntry = ConfigEntry
    config_entries.ConfigFlow = ConfigFlow
    config_entries.OptionsFlow = OptionsFlow

    class HomeAssistant:
        def __init__(self) -> None:
            self.data: dict[str, Any] = {}
            self.config_entries = MagicMock()
            self.config_entries.async_forward_entry_setups = AsyncMock(return_value=True)
            self.config_entries.async_unload_platforms = AsyncMock(return_value=True)
            self.config_entries.async_reload = AsyncMock(return_value=True)

    core.HomeAssistant = HomeAssistant
    core.callback = lambda fn: fn

    class ConfigEntryAuthFailed(Exception):
        pass

    class ConfigEntryNotReady(Exception):
        pass

    exceptions.ConfigEntryAuthFailed = ConfigEntryAuthFailed
    exceptions.ConfigEntryNotReady = ConfigEntryNotReady

    aiohttp_client.async_get_clientsession = MagicMock()
    entity_platform.AddEntitiesCallback = Any

    class TextSelectorType(StrEnum):
        PASSWORD = "password"
        TEXT = "text"

    @dataclass
    class TextSelectorConfig:
        type: TextSelectorType = TextSelectorType.TEXT

    class TextSelector:
        def __init__(self, config: TextSelectorConfig | None = None) -> None:
            self.config = config or TextSelectorConfig()

        def __call__(self, value: Any) -> str:
            if not isinstance(value, str):
                raise ValueError("expected str")
            return value

    class NumberSelectorMode(StrEnum):
        BOX = "box"
        SLIDER = "slider"

    @dataclass
    class NumberSelectorConfig:
        min: float | None = None
        max: float | None = None
        step: float | None = None
        mode: NumberSelectorMode = NumberSelectorMode.BOX
        unit_of_measurement: str | None = None

    class NumberSelector:
        def __init__(self, config: NumberSelectorConfig | None = None) -> None:
            self.config = config or NumberSelectorConfig()

        def __call__(self, value: Any) -> float | int:
            if not isinstance(value, (int, float)):
                raise ValueError("expected number")
            return value

    selector_mod.TextSelectorType = TextSelectorType
    selector_mod.TextSelectorConfig = TextSelectorConfig
    selector_mod.TextSelector = TextSelector
    selector_mod.NumberSelectorMode = NumberSelectorMode
    selector_mod.NumberSelectorConfig = NumberSelectorConfig
    selector_mod.NumberSelector = NumberSelector
    helpers.selector = selector_mod

    class SwitchDeviceClass(StrEnum):
        OUTLET = "outlet"
        SWITCH = "switch"

    class SwitchEntity:
        _attr_assumed_state: bool = False
        _attr_should_poll: bool = True
        _attr_has_entity_name: bool = False
        _attr_device_class: SwitchDeviceClass | None = None
        _attr_name: str | None = None
        _attr_unique_id: str | None = None
        _attr_is_on: bool | None = None
        _attr_extra_state_attributes: dict[str, Any] | None = None

        @property
        def name(self) -> str | None:
            return self._attr_name

        @property
        def unique_id(self) -> str | None:
            return self._attr_unique_id

        @property
        def is_on(self) -> bool | None:
            return self._attr_is_on

        @property
        def device_class(self) -> SwitchDeviceClass | None:
            return self._attr_device_class

        @property
        def extra_state_attributes(self) -> dict[str, Any] | None:
            return self._attr_extra_state_attributes

        @property
        def assumed_state(self) -> bool:
            return self._attr_assumed_state

        @property
        def should_poll(self) -> bool:
            return self._attr_should_poll

        @property
        def has_entity_name(self) -> bool:
            return self._attr_has_entity_name

        def async_write_ha_state(self) -> None:
            pass

    def async_redact_data(data: dict[str, Any], to_redact: set[str]) -> dict[str, Any]:
        return {k: "**REDACTED**" if k in to_redact else v for k, v in data.items()}

    diagnostics_mod.async_redact_data = async_redact_data
    switch_mod.SwitchDeviceClass = SwitchDeviceClass
    switch_mod.SwitchEntity = SwitchEntity

    sys.modules["homeassistant"] = ha
    sys.modules["homeassistant.const"] = const
    sys.modules["homeassistant.core"] = core
    sys.modules["homeassistant.exceptions"] = exceptions
    sys.modules["homeassistant.config_entries"] = config_entries
    sys.modules["homeassistant.data_entry_flow"] = data_entry_flow
    sys.modules["homeassistant.helpers"] = helpers
    sys.modules["homeassistant.helpers.aiohttp_client"] = aiohttp_client
    sys.modules["homeassistant.helpers.entity_platform"] = entity_platform
    sys.modules["homeassistant.helpers.selector"] = selector_mod
    sys.modules["homeassistant.components"] = components
    sys.modules["homeassistant.components.diagnostics"] = diagnostics_mod
    sys.modules["homeassistant.components.switch"] = switch_mod


_install_homeassistant_stubs()
