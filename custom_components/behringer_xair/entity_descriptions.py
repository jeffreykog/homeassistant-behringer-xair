"""Reusable entity descriptions for OSC-backed X-Air features."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntityDescription

from .client import channel_on_path
from .const import MixerCapabilities


@dataclass(frozen=True, kw_only=True)
class XAirSwitchEntityDescription(SwitchEntityDescription):
    """Description for an OSC-backed X-Air switch."""

    osc_path: Callable[[int], str]
    ha_to_osc: Callable[[bool], Any]
    osc_to_ha: Callable[[Any], bool | None]
    channel_name: Callable[[int], str]


INPUT_MUTE_SWITCH = XAirSwitchEntityDescription(
    key="input_mute",
    translation_key="input_mute",
    osc_path=channel_on_path,
    ha_to_osc=lambda muted: 0 if muted else 1,
    osc_to_ha=lambda value: None if value is None else not bool(value),
    channel_name=lambda channel: f"Input {channel} Mute",
)

SWITCH_DESCRIPTIONS: tuple[XAirSwitchEntityDescription, ...] = (INPUT_MUTE_SWITCH,)


def iter_input_channels(capabilities: MixerCapabilities) -> Iterable[int]:
    """Yield standard numbered input channels for a mixer model."""
    return range(1, capabilities.input_channels + 1)
