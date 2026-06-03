"""Coordinator for Behringer X-Air mixers."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .client import XAirClient, XAirError, channel_on_path
from .const import (
    CONF_MODEL,
    CONF_PORT,
    DEFAULT_OSC_PORT,
    DOMAIN,
    KEEPALIVE_INTERVAL,
    MODEL_CAPABILITIES,
    UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


class XAirCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Share mixer state across entities."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        self.config_entry = entry
        self.model = entry.data[CONF_MODEL]
        self.capabilities = MODEL_CAPABILITIES[self.model]
        self.host = entry.data[CONF_HOST]
        self.port = entry.data.get(CONF_PORT, DEFAULT_OSC_PORT)
        self.name = entry.data.get(CONF_NAME, self.model)
        self.client = XAirClient(hass, self.host, self.port, self._handle_message)
        self._keepalive_task: asyncio.Task[None] | None = None
        self._state: dict[str, Any] = {}
        self.mixer_available = False

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=UPDATE_INTERVAL),
        )

    async def async_config_entry_first_refresh(self) -> None:
        """Perform first refresh and start keepalive."""
        await self.client.async_start()
        self._keepalive_task = self.config_entry.async_create_background_task(
            self.hass,
            self._async_keepalive_loop(),
            "behringer_xair_keepalive",
        )
        await super().async_config_entry_first_refresh()

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch current channel states."""
        results = await asyncio.gather(
            *(
                self._async_read_channel_state(channel)
                for channel in range(1, self.capabilities.input_channels + 1)
            )
        )
        for result in results:
            if result is None:
                continue
            path, value = result
            self._state[path] = value
        self.mixer_available = any(result is not None for result in results)
        return dict(self._state)

    async def _async_read_channel_state(self, channel: int) -> tuple[str, Any] | None:
        """Read one channel state without blocking the whole coordinator."""
        path = channel_on_path(channel)
        try:
            return path, await self.client.async_read_field(path)
        except XAirError as err:
            _LOGGER.debug("Could not read %s from %s: %s", path, self.host, err)
            return None

    async def async_shutdown(self) -> None:
        """Stop background tasks."""
        if self._keepalive_task is not None:
            self._keepalive_task.cancel()
            try:
                await self._keepalive_task
            except asyncio.CancelledError:
                pass
            self._keepalive_task = None
        await self.client.async_stop()

    async def async_set_value(self, path: str, value: Any) -> None:
        """Write a value and update the shared state cache."""
        await self.client.async_write_field(path, value)
        self._state[path] = value
        self.mixer_available = True
        self.async_set_updated_data(dict(self._state))

    def get_value(self, path: str) -> Any:
        """Return a cached value for an OSC path."""
        return self.data.get(path) if self.data else None

    async def _async_keepalive_loop(self) -> None:
        """Keep the X-Air remote session alive."""
        while True:
            await self.client.async_keepalive()
            await asyncio.sleep(KEEPALIVE_INTERVAL)

    @callback
    def _handle_message(self, path: str, arguments: list[Any]) -> None:
        """Store incoming values from the client."""
        if arguments:
            self._state[path] = arguments[0]
            self.mixer_available = True
            self.async_set_updated_data(dict(self._state))
