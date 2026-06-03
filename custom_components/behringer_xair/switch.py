"""Switch entities for Behringer X-Air mixers."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_MODEL, CONF_SERIAL, DOMAIN
from .coordinator import XAirCoordinator
from .entity_descriptions import (
    SWITCH_DESCRIPTIONS,
    XAirSwitchEntityDescription,
    iter_input_channels,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up X-Air switch entities."""
    coordinator: XAirCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[XAirSwitch] = []

    for description in SWITCH_DESCRIPTIONS:
        for channel in iter_input_channels(coordinator.capabilities):
            entities.append(XAirSwitch(coordinator, entry, description, channel))

    async_add_entities(entities)


class XAirSwitch(CoordinatorEntity[XAirCoordinator], SwitchEntity):
    """OSC-backed X-Air switch."""

    entity_description: XAirSwitchEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: XAirCoordinator,
        entry: ConfigEntry,
        description: XAirSwitchEntityDescription,
        channel: int,
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)
        self.entity_description = description
        self.channel = channel
        self.osc_path = description.osc_path(channel)
        self._attr_unique_id = f"{entry.entry_id}_{description.key}_{channel:02d}"
        self._attr_translation_placeholders = {"channel": str(channel)}
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "manufacturer": "Behringer",
            "model": entry.data.get(CONF_MODEL),
            "name": entry.data.get(CONF_NAME),
            "serial_number": entry.data.get(CONF_SERIAL),
        }

    @property
    def name(self) -> str:
        """Return a logical entity name."""
        return self.entity_description.channel_name(self.channel)

    @property
    def is_on(self) -> bool | None:
        """Return whether the switch is on in Home Assistant terms."""
        return self.entity_description.osc_to_ha(self.coordinator.get_value(self.osc_path))

    @property
    def available(self) -> bool:
        """Return whether the mixer and this channel state are available."""
        return self.coordinator.mixer_available and self.coordinator.get_value(self.osc_path) is not None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on the Home Assistant switch."""
        await self.coordinator.async_set_value(
            self.osc_path,
            self.entity_description.ha_to_osc(True),
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off the Home Assistant switch."""
        await self.coordinator.async_set_value(
            self.osc_path,
            self.entity_description.ha_to_osc(False),
        )
