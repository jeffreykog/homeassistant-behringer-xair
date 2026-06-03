"""Small OSC encoder/decoder for X-Air UDP messages."""

from __future__ import annotations

import struct
from typing import Any


class OSCError(ValueError):
    """Raised when an OSC packet cannot be parsed."""


def encode_message(address: str, *arguments: Any) -> bytes:
    """Encode a simple OSC message."""
    if not address.startswith("/"):
        raise ValueError("OSC address must start with '/'")

    tags = "," + "".join(_tag_for_argument(argument) for argument in arguments)
    payload = [_encode_string(address), _encode_string(tags)]
    payload.extend(_encode_argument(argument) for argument in arguments)
    return b"".join(payload)


def decode_message(data: bytes) -> tuple[str, list[Any]]:
    """Decode a simple OSC message."""
    address, offset = _decode_string(data, 0)
    tags, offset = _decode_string(data, offset)

    if not tags.startswith(","):
        raise OSCError("OSC type tag string is missing")

    arguments: list[Any] = []
    for tag in tags[1:]:
        if tag == "i":
            _require_size(data, offset, 4)
            arguments.append(struct.unpack(">i", data[offset : offset + 4])[0])
            offset += 4
        elif tag == "f":
            _require_size(data, offset, 4)
            arguments.append(struct.unpack(">f", data[offset : offset + 4])[0])
            offset += 4
        elif tag == "s":
            value, offset = _decode_string(data, offset)
            arguments.append(value)
        elif tag == "T":
            arguments.append(True)
        elif tag == "F":
            arguments.append(False)
        else:
            raise OSCError(f"Unsupported OSC type tag: {tag}")

    return address, arguments


def _tag_for_argument(argument: Any) -> str:
    if isinstance(argument, bool):
        return "T" if argument else "F"
    if isinstance(argument, int):
        return "i"
    if isinstance(argument, float):
        return "f"
    if isinstance(argument, str):
        return "s"
    raise TypeError(f"Unsupported OSC argument type: {type(argument)!r}")


def _encode_argument(argument: Any) -> bytes:
    if isinstance(argument, bool):
        return b""
    if isinstance(argument, int):
        return struct.pack(">i", argument)
    if isinstance(argument, float):
        return struct.pack(">f", argument)
    if isinstance(argument, str):
        return _encode_string(argument)
    raise TypeError(f"Unsupported OSC argument type: {type(argument)!r}")


def _encode_string(value: str) -> bytes:
    raw = value.encode("utf-8") + b"\0"
    padding = (4 - (len(raw) % 4)) % 4
    return raw + (b"\0" * padding)


def _decode_string(data: bytes, offset: int) -> tuple[str, int]:
    try:
        end = data.index(b"\0", offset)
    except ValueError as err:
        raise OSCError("OSC string is not null terminated") from err

    value = data[offset:end].decode("utf-8")
    next_offset = end + 1
    next_offset += (4 - (next_offset % 4)) % 4
    return value, next_offset


def _require_size(data: bytes, offset: int, size: int) -> None:
    if len(data) < offset + size:
        raise OSCError("OSC packet ended unexpectedly")
