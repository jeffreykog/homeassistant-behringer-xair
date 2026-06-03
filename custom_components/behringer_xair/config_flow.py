"""Config flow for Behringer X-Air."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.data_entry_flow import FlowResult

from .client import (
    XAirConnectionError,
    XAirDiscoveryResult,
    async_discover_mixers,
    async_probe_mixer,
)
from .const import CONF_MODEL, CONF_PORT, CONF_SERIAL, DEFAULT_OSC_PORT, DOMAIN, MODEL_CAPABILITIES

CONF_DISCOVERED = "discovered"


class BehringerXAirConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Behringer X-Air."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._discovered: dict[str, XAirDiscoveryResult] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Handle setup from the UI."""
        errors: dict[str, str] = {}

        if user_input is not None:
            selected = user_input.get(CONF_DISCOVERED)
            host = user_input.get(CONF_HOST)
            port = user_input.get(CONF_PORT, DEFAULT_OSC_PORT)

            if selected:
                return await self._async_create_from_discovery(self._discovered[selected])

            if host:
                try:
                    result = await async_probe_mixer(self.hass, host, port)
                except XAirConnectionError:
                    errors["base"] = "cannot_connect"
                else:
                    return await self._async_create_from_discovery(result)

        if not self._discovered:
            self._discovered = {
                result.host: result
                for result in await async_discover_mixers(self.hass)
                if result.model in MODEL_CAPABILITIES
            }

        schema_fields: dict[Any, Any] = {
            vol.Optional(CONF_HOST): str,
            vol.Optional(CONF_PORT, default=DEFAULT_OSC_PORT): int,
        }
        if self._discovered:
            schema_fields[
                vol.Optional(CONF_DISCOVERED)
            ] = vol.In({host: result.title for host, result in self._discovered.items()})

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(schema_fields),
            errors=errors,
        )

    async def _async_create_from_discovery(self, result: XAirDiscoveryResult) -> FlowResult:
        """Create an entry from a discovery/probe result."""
        if result.model not in MODEL_CAPABILITIES:
            return self.async_abort(reason="unsupported_model")

        unique_id = result.serial or f"{result.model}_{result.host}"
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: result.host})

        title = result.name or f"Behringer {result.model}"
        return self.async_create_entry(
            title=title,
            data={
                CONF_HOST: result.host,
                CONF_PORT: result.port,
                CONF_NAME: title,
                CONF_MODEL: result.model,
                CONF_SERIAL: result.serial,
            },
        )
