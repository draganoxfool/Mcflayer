"""Runtime helpers shared by generated protocol modules and the schema interpreter.

Generated modules contain the actual control flow (containers, arrays, switches); this module only
holds leaf encoders whose behaviour is identical for every version and the few primitive helpers
worth sharing. Keeping the native leaf codecs here avoids copying NBT, slot or metadata rules into
generated source.
"""

from __future__ import annotations

import math
from typing import Any

from pyflayer.data.features import Features
from pyflayer.errors import MalformedPacket, UnknownPacket, UnsupportedType
from pyflayer.protocol.buffer import PacketReader, PacketWriter
from pyflayer.protocol.native.entity_metadata import EntityMetadataLoopCodec
from pyflayer.protocol.types.nbt import read_nbt, write_nbt
from pyflayer.protocol.types.slot import read_slot, write_slot
from pyflayer.protocol.varint import encode_varint

__all__ = [
    "Features",
    "MalformedPacket",
    "PacketReader",
    "PacketWriter",
    "mapper_id",
    "read_bitfield",
    "read_bitflags_dict",
    "read_bitflags_table",
    "read_entity_metadata",
    "read_nbt_value",
    "read_slot",
    "unknown_name",
    "unknown_packet",
    "write_bitfield",
    "write_bitflags_dict",
    "write_bitflags_table",
    "write_entity_metadata",
    "write_nbt_value",
    "write_slot",
]

_LEGACY_METADATA = EntityMetadataLoopCodec()


def unknown_packet(packet_id: int, raw: bytes, state: str, direction: str) -> UnknownPacket:
    """Build the same ``UnknownPacket`` the registry raises."""
    return UnknownPacket(
        f"unknown packet id 0x{packet_id:02x}",
        packet_id=packet_id,
        raw=raw,
        state=state,
        direction=direction,
    )


def mapper_id(mapping: dict[str, int], value: str) -> int:
    """Reverse-map a mapper name, raising the registry's error for unknown names."""
    try:
        return mapping[value]
    except KeyError as exc:
        raise MalformedPacket("mapper value not in mappings", value=value) from exc


def unknown_name(name: str) -> UnsupportedType:
    """Build the error for an unknown packet name."""
    return UnsupportedType(f"unknown packet name {name!r}", type_name=name)


def read_nbt_value(reader: PacketReader, *, named: bool) -> Any:
    """Read network NBT and unwrap the named-root wrapper."""
    value = read_nbt(reader, named=named)
    return value.value if hasattr(value, "value") else value


def write_nbt_value(writer: PacketWriter, value: Any, *, named: bool) -> None:
    """Write network NBT without a root name when ``named`` is false."""
    writer.write_bytes(write_nbt(value, named=named))


def read_bitfield(
    reader: PacketReader, fields: tuple[tuple[str, int, bool], ...]
) -> dict[str, int]:
    """Read a whole number of bits, big-endian, in field order."""
    total = sum(size for _, size, _ in fields)
    if total <= 0:
        return {name: 0 for name, _, _ in fields}
    size = (total + 7) // 8
    raw = reader.read_bytes(size)
    packed = int.from_bytes(raw, "big") >> (size * 8 - total)
    result: dict[str, int] = {}
    remaining = total
    for name, width, signed in fields:
        remaining -= width
        value = (packed >> remaining) & ((1 << width) - 1)
        if signed and value & (1 << (width - 1)):
            value -= 1 << width
        result[name] = value
    return result


def write_bitfield(
    writer: PacketWriter, value: Any, fields: tuple[tuple[str, int, bool], ...]
) -> None:
    """Write a bitfield, accepting the decoded dict or an object with matching attributes."""
    if not isinstance(value, dict):
        if all(hasattr(value, name) for name, _, _ in fields):
            value = {name: getattr(value, name) for name, _, _ in fields}
        else:
            raise TypeError("bitfield value must be a dict or a matching object")
    total = sum(size for _, size, _ in fields)
    packed = 0
    remaining = total
    for name, width, _signed in fields:
        remaining -= width
        raw = int(value.get(name, 0)) & ((1 << width) - 1)
        packed |= raw << remaining
    size = (total + 7) // 8
    writer.write_bytes((packed << (size * 8 - total)).to_bytes(size, "big"))


def read_bitflags_table(
    reader: PacketReader, flags: tuple[tuple[str, int], ...]
) -> dict[str, bool]:
    total = sum(size for _, size in flags)
    if total <= 0:
        return {name: False for name, _ in flags}
    size = (total + 7) // 8
    packed = int.from_bytes(reader.read_bytes(size), "big") >> (size * 8 - total)
    result: dict[str, bool] = {}
    remaining = total
    for name, width in flags:
        remaining -= width
        result[name] = bool((packed >> remaining) & ((1 << width) - 1))
    return result


def write_bitflags_table(
    writer: PacketWriter, value: Any, flags: tuple[tuple[str, int], ...]
) -> None:
    if not isinstance(value, dict):
        raise TypeError("bitflags value must be a dict")
    total = sum(size for _, size in flags)
    packed = 0
    remaining = total
    for name, width in flags:
        remaining -= width
        if value.get(name):
            packed |= ((1 << width) - 1) << remaining
    size = (total + 7) // 8
    writer.write_bytes((packed << (size * 8 - total)).to_bytes(size, "big"))


def read_bitflags_dict(reader: PacketReader, inner: str, flags: tuple[str, ...]) -> dict[str, bool]:
    """``bitflags`` in ``{"type": "u32", "flags": [...]}`` form (1.13+)."""
    del inner
    raise UnsupportedType(
        "generated bitflags-dict support is not implemented yet",
        type_name="bitflags",
        hint="use the interpreted fallback or extend protocol/schema/runtime.py",
    )


def write_bitflags_dict(
    writer: PacketWriter, value: Any, inner: str, flags: tuple[str, ...]
) -> None:
    del writer, value, inner, flags
    raise UnsupportedType(
        "generated bitflags-dict support is not implemented yet",
        type_name="bitflags",
        hint="use the interpreted fallback or extend protocol/schema/runtime.py",
    )


def read_entity_metadata(reader: PacketReader, ctx: dict[str, Any]) -> Any:
    """Legacy (1.8) entity metadata: header packs type in the top three bits."""
    return _LEGACY_METADATA.read(reader, ctx)


def write_entity_metadata(writer: PacketWriter, value: Any, ctx: dict[str, Any]) -> None:
    _LEGACY_METADATA.write(writer, value, ctx)


def encode_packet_id(packet_id: int) -> bytes:
    """Encode a packet id for callers that build frames themselves."""
    return encode_varint(packet_id)


def sanitize_float(value: float) -> float:
    """NaN cannot be packed by ``lpVec3``; mirror the compiler's behaviour."""
    return 0.0 if math.isnan(value) else value
