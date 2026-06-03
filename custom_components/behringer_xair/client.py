"""OSC client for Behringer X-Air mixers."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import socket
import time
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DEFAULT_OSC_PORT, DISCOVERY_TIMEOUT, OSC_XINFO, OSC_XREMOTE, REQUEST_TIMEOUT
from .osc import OSCError, decode_message, encode_message


class XAirError(Exception):
    """Base error for X-Air communication."""


class XAirConnectionError(XAirError):
    """Raised when the mixer cannot be reached."""


@dataclass(frozen=True)
class XAirDiscoveryResult:
    """A mixer found on the network."""

    host: str
    port: int
    name: str | None
    model: str | None
    firmware: str | None
    serial: str | None

    @property
    def title(self) -> str:
        """Return a friendly title for the discovered mixer."""
        bits = [bit for bit in (self.name, self.model, self.host) if bit]
        return " - ".join(bits)


class XAirClient:
    """OSC client with request helpers and an optional push listener."""

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        port: int = DEFAULT_OSC_PORT,
        callback: Callable[[str, list[Any]], None] | None = None,
    ) -> None:
        """Initialize the client."""
        self.hass = hass
        self.host = host
        self.port = port
        self._callback = callback
        self._transport: asyncio.DatagramTransport | None = None

    async def async_send(self, path: str, *arguments: Any) -> None:
        """Send an OSC message without waiting for a reply."""
        packet = encode_message(path, *arguments)
        if self._transport is not None:
            self._transport.sendto(packet)
            return

        await self.hass.async_add_executor_job(self._send_packet, packet)

    async def async_start(self) -> None:
        """Start a persistent UDP listener for X-Air push updates."""
        if self._transport is not None:
            return

        transport, _protocol = await self.hass.loop.create_datagram_endpoint(
            lambda: _XAirDatagramProtocol(self._notify),
            remote_addr=(self.host, self.port),
        )
        self._transport = transport

    async def async_stop(self) -> None:
        """Stop the persistent UDP listener."""
        if self._transport is not None:
            self._transport.close()
            self._transport = None

    async def async_query(self, path: str, timeout: float = REQUEST_TIMEOUT) -> list[Any]:
        """Query a mixer OSC path and return the first reply for that path."""
        packet = encode_message(path)
        replies = await self.hass.async_add_executor_job(
            _send_and_receive,
            self.host,
            self.port,
            packet,
            timeout,
            False,
        )
        for reply_path, arguments, _addr in replies:
            self._notify(reply_path, arguments)
            if reply_path == path:
                return arguments
        raise XAirConnectionError(f"No reply for {path}")

    async def async_write_field(self, path: str, value: Any) -> None:
        """Write a generic OSC-backed mixer field."""
        await self.async_send(path, value)
        self._notify(path, [value])

    async def async_read_field(self, path: str) -> Any:
        """Read a generic OSC-backed mixer field."""
        arguments = await self.async_query(path)
        return arguments[0] if arguments else None

    async def async_keepalive(self) -> None:
        """Keep the X-Air remote session active."""
        await self.async_send(OSC_XREMOTE)

    async def async_get_channel_on(self, channel: int) -> bool:
        """Return whether an input channel is on/unmuted."""
        value = await self.async_read_field(channel_on_path(channel))
        return bool(value)

    async def async_set_channel_on(self, channel: int, enabled: bool) -> None:
        """Set whether an input channel is on/unmuted."""
        await self.async_write_field(channel_on_path(channel), 1 if enabled else 0)

    def _send_packet(self, packet: bytes) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.sendto(packet, (self.host, self.port))

    def _notify(self, path: str, arguments: list[Any]) -> None:
        if self._callback is not None:
            self._callback(path, arguments)


class _XAirDatagramProtocol(asyncio.DatagramProtocol):
    """Receive OSC packets from the mixer."""

    def __init__(self, callback: Callable[[str, list[Any]], None]) -> None:
        """Initialize the protocol."""
        self._callback = callback

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        """Handle an incoming UDP datagram."""
        try:
            path, arguments = decode_message(data)
        except (OSCError, UnicodeDecodeError):
            return
        self._callback(path, arguments)


async def async_discover_mixers(
    hass: HomeAssistant,
    timeout: float = DISCOVERY_TIMEOUT,
    port: int = DEFAULT_OSC_PORT,
) -> list[XAirDiscoveryResult]:
    """Discover X-Air mixers using the OSC /xinfo broadcast."""
    packet = encode_message(OSC_XINFO)
    replies = await hass.async_add_executor_job(
        _send_and_receive,
        "255.255.255.255",
        port,
        packet,
        timeout,
        True,
    )

    discoveries: dict[str, XAirDiscoveryResult] = {}
    for path, arguments, addr in replies:
        if path != OSC_XINFO:
            continue
        result = _parse_xinfo_reply(addr[0], port, arguments)
        discoveries[result.host] = result

    return list(discoveries.values())


async def async_probe_mixer(
    hass: HomeAssistant,
    host: str,
    port: int = DEFAULT_OSC_PORT,
    timeout: float = REQUEST_TIMEOUT,
) -> XAirDiscoveryResult:
    """Probe one mixer by host."""
    packet = encode_message(OSC_XINFO)
    replies = await hass.async_add_executor_job(
        _send_and_receive,
        host,
        port,
        packet,
        timeout,
        False,
    )
    for path, arguments, addr in replies:
        if path == OSC_XINFO:
            return _parse_xinfo_reply(addr[0], port, arguments)
    raise XAirConnectionError("No X-Air mixer replied")


def channel_on_path(channel: int) -> str:
    """Return the OSC on/off path for an input channel."""
    return f"/ch/{channel:02d}/mix/on"


def _send_and_receive(
    host: str,
    port: int,
    packet: bytes,
    timeout: float,
    broadcast: bool,
) -> list[tuple[str, list[Any], tuple[str, int]]]:
    replies: list[tuple[str, list[Any], tuple[str, int]]] = []
    deadline = time.monotonic() + timeout

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        if broadcast:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(packet, (host, port))

        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            sock.settimeout(remaining)
            try:
                data, addr = sock.recvfrom(8192)
            except TimeoutError:
                break
            except socket.timeout:
                break

            try:
                path, arguments = decode_message(data)
            except (OSCError, UnicodeDecodeError):
                continue
            replies.append((path, arguments, addr))

    return replies


def _parse_xinfo_reply(host: str, port: int, arguments: list[Any]) -> XAirDiscoveryResult:
    values = [str(argument) for argument in arguments]
    model = _find_model(values)
    name = values[1] if len(values) > 1 else None
    firmware = values[3] if len(values) > 3 else None
    serial = values[4] if len(values) > 4 else None
    return XAirDiscoveryResult(
        host=host,
        port=port,
        name=name,
        model=model,
        firmware=firmware,
        serial=serial,
    )


def _find_model(values: list[str]) -> str | None:
    for value in values:
        upper = value.upper()
        for model in ("XR12", "XR16", "XR18"):
            if model in upper:
                return model
    return None
