"""Constants for the Behringer X-Air integration."""

from __future__ import annotations

from dataclasses import dataclass

DOMAIN = "behringer_xair"

CONF_MODEL = "model"
CONF_PORT = "port"
CONF_SERIAL = "serial"

DEFAULT_OSC_PORT = 10024
DISCOVERY_TIMEOUT = 3.0
KEEPALIVE_INTERVAL = 8
REQUEST_TIMEOUT = 2.0
UPDATE_INTERVAL = 10

OSC_XINFO = "/xinfo"
OSC_XREMOTE = "/xremote"


@dataclass(frozen=True)
class MixerCapabilities:
    """Capabilities exposed by a mixer model."""

    model: str
    input_channels: int


MODEL_CAPABILITIES: dict[str, MixerCapabilities] = {
    "XR12": MixerCapabilities(model="XR12", input_channels=12),
    "XR16": MixerCapabilities(model="XR16", input_channels=16),
    "XR18": MixerCapabilities(model="XR18", input_channels=16),
}

SUPPORTED_MODELS = tuple(MODEL_CAPABILITIES)
