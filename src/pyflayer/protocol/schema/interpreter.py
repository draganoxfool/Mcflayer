"""Interpreted protocol backend.

This is the slow, debuggable reference implementation: it walks the raw ProtoDef schema for every
field instead of building codec objects or generated Python. It exists so the generated codecs and
the compile-on-first-use codecs can be checked against an independent implementation.

It is not used for normal packet processing; :class:`~pyflayer.protocol.registry.PacketRegistry`
stays the default.

Examples:
    >>> from pyflayer.data import McData
    >>> from pyflayer.protocol.schema.interpreter import SchemaInterpreter
    >>> from pyflayer.protocol.varint import encode_varint
    >>> interp = SchemaInterpreter(McData.load("1.8.9").protocol, McData.load("1.8.9").features)
    >>> interp.decode("play", "toServer", encode_varint(0x01) + b"\\x02hello\\x00").name
    'chat'
"""

from __future__ import annotations

from typing import Any

from pyflayer.data.features import Features
from pyflayer.data.loader import ProtocolSchema
from pyflayer.errors import MalformedPacket, UnknownPacket, UnsupportedType
from pyflayer.protocol.buffer import PacketReader, PacketWriter
from pyflayer.protocol.native.entity_metadata import EntityMetadataLoopCodec
from pyflayer.protocol.protodef import (
    Packet,
    _parse_int_key,
    packet_mappings,
    packet_specs,
)
from pyflayer.protocol.types.nbt import read_nbt, write_nbt
from pyflayer.protocol.types.slot import read_slot, write_slot
from pyflayer.protocol.varint import decode_varint, encode_varint

__all__ = ["SchemaInterpreter"]

Ctx = dict[str, Any]
_LEGACY_METADATA = EntityMetadataLoopCodec()


class SchemaInterpreter:
    """Direct interpreter for one :class:`ProtocolSchema`."""

    def __init__(self, protocol: ProtocolSchema, features: Features) -> None:
        self.protocol = protocol
        self.features = features
        self._ids = {
            (state, direction): packet_mappings(protocol, state, direction)
            for state in protocol.states
            for direction in protocol.states[state]
        }
        self._specs = {
            (state, direction): packet_specs(protocol, state, direction)
            for state in protocol.states
            for direction in protocol.states[state]
        }

    # ------------------------------------------------------------------ packets
    def decode(self, state: str, direction: str, payload: bytes, *, strict: bool = True) -> Packet:
        """Decode a full payload (packet id plus fields)."""
        packet_id, consumed = decode_varint(payload)
        name = self._ids.get((state, direction), {}).get(packet_id)
        if name is None:
            raise UnknownPacket(
                f"unknown packet id 0x{packet_id:02x}",
                packet_id=packet_id,
                raw=payload[consumed:],
                state=state,
                direction=direction,
            )
        spec = self._specs[(state, direction)].get(name)
        if spec is None:
            raise UnsupportedType(f"packet {name!r} is not declared", type_name=name)
        reader = PacketReader(payload[consumed:], features=self.features, packet_name=name)
        fields = self.read_type(spec, reader, {}, state, direction)
        reader.ensure_finished(strict=strict)
        if not isinstance(fields, dict):
            raise MalformedPacket("packet fields must decode to a dict", packet=name)
        return Packet(name, fields, state, direction, raw_len=len(payload))

    def encode(self, state: str, direction: str, name: str, fields: dict[str, Any]) -> bytes:
        """Encode a packet by name, including its id."""
        packet_id = {
            value: key for key, value in self._ids.get((state, direction), {}).items()
        }.get(name)
        if packet_id is None:
            raise UnsupportedType(f"unknown packet name {name!r}", type_name=name)
        spec = self._specs[(state, direction)].get(name)
        if spec is None:
            raise UnsupportedType(f"packet {name!r} is not declared", type_name=name)
        writer = PacketWriter(features=self.features)
        writer.write_bytes(encode_varint(packet_id))
        self.write_type(spec, writer, fields, {}, state, direction)
        return writer.to_bytes()

    # ------------------------------------------------------------------ types
    def read_type(
        self, spec: Any, reader: PacketReader, ctx: Ctx, state: str, direction: str
    ) -> Any:
        """Read one type specification."""
        if isinstance(spec, str):
            return self._read_named(spec, reader, ctx, state, direction)
        if isinstance(spec, (list, tuple)) and spec:
            name = spec[0]
            params = spec[1] if len(spec) > 1 else None
            if not isinstance(name, str):
                raise UnsupportedType("unsupported protodef type head", type_name=repr(name))
            declared = self.protocol.types(state, direction).get(
                name, self.protocol.global_types.get(name)
            )
            if declared is not None and declared != "native":
                if (
                    isinstance(params, dict)
                    and isinstance(declared, (list, tuple))
                    and declared
                    and declared[0] == "switch"
                    and isinstance(declared[1], dict)
                ):
                    body = dict(declared[1])
                    body.update(params)
                    return self.read_type(["switch", body], reader, ctx, state, direction)
                return self._read_named(name, reader, ctx, state, direction)
            return self._read_native(name, params, reader, ctx, state, direction)
        raise UnsupportedType("unsupported protodef type", type_name=repr(spec))

    def write_type(
        self,
        spec: Any,
        writer: PacketWriter,
        value: Any,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        """Write one type specification."""
        if isinstance(spec, str):
            self._write_named(spec, writer, value, ctx, state, direction)
            return
        if isinstance(spec, (list, tuple)) and spec:
            name = spec[0]
            params = spec[1] if len(spec) > 1 else None
            if not isinstance(name, str):
                raise UnsupportedType("unsupported protodef type head", type_name=repr(name))
            declared = self.protocol.types(state, direction).get(
                name, self.protocol.global_types.get(name)
            )
            if declared is not None and declared != "native":
                if (
                    isinstance(params, dict)
                    and isinstance(declared, (list, tuple))
                    and declared
                    and declared[0] == "switch"
                    and isinstance(declared[1], dict)
                ):
                    body = dict(declared[1])
                    body.update(params)
                    self.write_type(["switch", body], writer, value, ctx, state, direction)
                    return
                self._write_named(name, writer, value, ctx, state, direction)
                return
            self._write_native(name, params, writer, value, ctx, state, direction)
            return
        raise UnsupportedType("unsupported protodef type", type_name=repr(spec))

    # ------------------------------------------------------------------ names
    def _read_named(
        self, name: str, reader: PacketReader, ctx: Ctx, state: str, direction: str
    ) -> Any:
        if name == "slot":
            return read_slot(reader, self.features)
        local = self.protocol.types(state, direction)
        if name in local:
            return self.read_type(local[name], reader, ctx, state, direction)
        spec = self.protocol.global_types.get(name)
        if spec is not None and spec != "native":
            return self.read_type(spec, reader, ctx, state, direction)
        return self._read_native(name, None, reader, ctx, state, direction)

    def _write_named(
        self,
        name: str,
        writer: PacketWriter,
        value: Any,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        if name == "slot":
            write_slot(value, writer, self.features)
            return
        local = self.protocol.types(state, direction)
        if name in local:
            self.write_type(local[name], writer, value, ctx, state, direction)
            return
        spec = self.protocol.global_types.get(name)
        if spec is not None and spec != "native":
            self.write_type(spec, writer, value, ctx, state, direction)
            return
        self._write_native(name, None, writer, value, ctx, state, direction)

    # ------------------------------------------------------------------ native
    def _read_native(
        self,
        name: str,
        params: Any,
        reader: PacketReader,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> Any:
        p: dict[str, Any] = params if isinstance(params, dict) else {}
        if name in {"u8", "i8", "u16", "i16", "u32", "i32", "u64", "i64", "f32", "f64", "bool"}:
            return getattr(reader, f"read_{name}")()
        if name == "varint":
            return reader.read_varint()
        if name == "varlong":
            return reader.read_varlong()
        if name == "void":
            return None
        if name == "UUID":
            return reader.read_uuid()
        if name in {"pstring", "string"}:
            count = self._read_count(p, reader, ctx, state, direction)
            return reader.read_string_bytes(int(count), max_chars=int(p.get("maxLength", 32767)))
        if name == "buffer":
            count = self._read_count(p, reader, ctx, state, direction)
            if count < 0:
                raise MalformedPacket("negative buffer length", length=count)
            return reader.read_bytes(int(count))
        if name == "restBuffer":
            return reader.read_remaining()
        if name == "array":
            return self._read_array(p, reader, ctx, state, direction)
        if name == "container":
            return self._read_container(params, reader, ctx, state, direction)
        if name == "switch":
            return self._read_switch(p, reader, ctx, state, direction)
        if name == "option":
            inner = p.get("type") if isinstance(params, dict) else params
            if inner is None:
                inner = "void"
            return (
                self.read_type(inner, reader, ctx, state, direction) if reader.read_bool() else None
            )
        if name == "bitfield":
            return self._read_bitfield(list(params or []), reader)
        if name == "bitflags":
            return self._read_bitflags(params, reader, ctx, state, direction)
        if name == "mapper":
            number = int(self.read_type(p.get("type", "varint"), reader, ctx, state, direction))
            mappings = p.get("mappings", {})
            if not isinstance(mappings, dict):
                return number
            return {_parse_int_key(k): v for k, v in mappings.items()}.get(number, number)
        if name in {"nbt", "optionalNbt", "anonymousNbt"}:
            if name == "optionalNbt" and not reader.read_bool():
                return None
            value = read_nbt(reader, named=name != "anonymousNbt")
            return value.value if hasattr(value, "value") else value
        if name == "position":
            return reader.read_position(packed_xzy=self.features.position_packed_xzy)
        if name == "slot":
            return read_slot(reader, self.features)
        if name == "entityMetadataLoop":
            return self._read_metadata_loop(params, reader, ctx, state, direction)
        if name == "anonOptionalNbt":
            if not reader.read_bool():
                return None
            return read_nbt(reader, named=False)
        raise UnsupportedType(
            f"protodef type {name!r} is not implemented",
            type_name=name,
            state=state,
            direction=direction,
            hint="implement it in protocol/schema/interpreter.py",
        )

    def _write_native(
        self,
        name: str,
        params: Any,
        writer: PacketWriter,
        value: Any,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        p: dict[str, Any] = params if isinstance(params, dict) else {}
        if name in {"u8", "i8", "u16", "i16", "u32", "i32", "u64", "i64", "f32", "f64", "bool"}:
            getattr(writer, f"write_{name}")(value)
            return
        if name == "varint":
            writer.write_varint(int(value))
            return
        if name == "varlong":
            writer.write_varlong(int(value))
            return
        if name == "void":
            return
        if name == "UUID":
            writer.write_uuid(value)
            return
        if name in {"pstring", "string"}:
            if not isinstance(value, str):
                raise TypeError("string field must be str")
            max_chars = int(p.get("maxLength", 32767))
            self._write_count(p, writer, len(value.encode("utf-8")), ctx, state, direction)
            writer.write_string_body(value, max_chars=max_chars)
            return
        if name == "buffer":
            data = bytes(value)
            self._write_count(p, writer, len(data), ctx, state, direction)
            writer.write_bytes(data)
            return
        if name == "restBuffer":
            writer.write_bytes(bytes(value))
            return
        if name == "array":
            self._write_array(p, writer, value, ctx, state, direction)
            return
        if name == "container":
            self._write_container(params, writer, value, ctx, state, direction)
            return
        if name == "switch":
            self._write_switch(p, writer, value, ctx, state, direction)
            return
        if name == "option":
            inner = p.get("type") if isinstance(params, dict) else params
            if inner is None:
                inner = "void"
            writer.write_bool(value is not None)
            if value is not None:
                self.write_type(inner, writer, value, ctx, state, direction)
            return
        if name == "bitfield":
            self._write_bitfield(list(params or []), writer, value)
            return
        if name == "bitflags":
            self._write_bitflags(params, writer, value, ctx, state, direction)
            return
        if name == "mapper":
            mappings = p.get("mappings", {})
            if isinstance(value, str):
                inverse = (
                    {str(v): _parse_int_key(k) for k, v in mappings.items()}
                    if isinstance(mappings, dict)
                    else {}
                )
                if value not in inverse:
                    raise MalformedPacket("mapper value not in mappings", value=value)
                number: Any = inverse[value]
            else:
                number = int(value)
            self.write_type(p.get("type", "varint"), writer, number, ctx, state, direction)
            return
        if name in {"nbt", "optionalNbt", "anonymousNbt"}:
            if name == "optionalNbt":
                writer.write_bool(value is not None)
                if value is None:
                    return
            writer.write_bytes(write_nbt(value, named=name != "anonymousNbt"))
            return
        if name == "position":
            writer.write_position(value, packed_xzy=self.features.position_packed_xzy)
            return
        if name == "slot":
            write_slot(value, writer, self.features)
            return
        if name == "entityMetadataLoop":
            self._write_metadata_loop(params, writer, value, ctx, state, direction)
            return
        if name == "anonOptionalNbt":
            writer.write_bool(value is not None)
            if value is not None:
                writer.write_bytes(write_nbt(value, named=False))
            return
        raise UnsupportedType(
            f"protodef type {name!r} is not implemented",
            type_name=name,
            state=state,
            direction=direction,
            hint="implement it in protocol/schema/interpreter.py",
        )

    # ------------------------------------------------------------------ helpers
    def _read_count(
        self, params: dict[str, Any], reader: PacketReader, ctx: Ctx, state: str, direction: str
    ) -> int:
        count_type = params.get("countType", "varint")
        return int(self.read_type(count_type, reader, ctx, state, direction))

    def _write_count(
        self,
        params: dict[str, Any],
        writer: PacketWriter,
        value: int,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        count_type = params.get("countType", "varint")
        self.write_type(count_type, writer, value, ctx, state, direction)

    def _read_array(
        self, params: dict[str, Any], reader: PacketReader, ctx: Ctx, state: str, direction: str
    ) -> list[Any]:
        if "countType" in params:
            length = int(self.read_type(params["countType"], reader, ctx, state, direction))
        elif "count" in params:
            count = params["count"]
            if isinstance(count, int):
                length = count
            elif isinstance(count, str):
                value = ctx.get(count)
                if not isinstance(value, int):
                    raise MalformedPacket("array count field is missing", field=count)
                length = value
            else:
                length = int(self.read_type(count, reader, ctx, state, direction))
        else:
            length = reader.read_varint()
        if length < 0:
            raise MalformedPacket("negative array length", length=length)
        element = params.get("type", "u8")
        return [self.read_type(element, reader, ctx, state, direction) for _ in range(length)]

    def _write_array(
        self,
        params: dict[str, Any],
        writer: PacketWriter,
        value: Any,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        items = list(value)
        if "countType" in params:
            self.write_type(params["countType"], writer, len(items), ctx, state, direction)
        elif "count" in params:
            count = params["count"]
            if isinstance(count, str) and ctx.get(count) != len(items):
                ctx[count] = len(items)
        else:
            writer.write_varint(len(items))
        element = params.get("type", "u8")
        for item in items:
            self.write_type(element, writer, item, ctx, state, direction)

    def _read_container(
        self, params: Any, reader: PacketReader, ctx: Ctx, state: str, direction: str
    ) -> dict[str, Any]:
        local = dict(ctx)
        result: dict[str, Any] = {}
        entries = params if isinstance(params, list) else []
        for entry in entries:
            spec = entry.get("type")
            field_name = entry.get("name")
            anon = bool(entry.get("anon", False))
            value = self.read_type(spec, reader, local, state, direction)
            if anon:
                if isinstance(value, dict):
                    result.update(value)
                    local.update(value)
                else:
                    result[f"__anon_{len(result)}"] = value
            else:
                result[str(field_name)] = value
                local[str(field_name)] = value
        return result

    def _write_container(
        self,
        params: Any,
        writer: PacketWriter,
        value: Any,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        if not isinstance(value, dict):
            raise TypeError("container value must be a dict")
        local = dict(ctx)
        entries = params if isinstance(params, list) else []
        for entry in entries:
            spec = entry.get("type")
            field_name = entry.get("name")
            if entry.get("anon", False):
                self.write_type(spec, writer, value, local, state, direction)
                continue
            field_value = value.get(str(field_name))
            self.write_type(spec, writer, field_value, local, state, direction)
            local[str(field_name)] = field_value

    def _read_switch(
        self, params: dict[str, Any], reader: PacketReader, ctx: Ctx, state: str, direction: str
    ) -> Any:
        key = str(params.get("compareTo", ""))
        while key.startswith("../"):
            key = key[3:]
        if key.startswith("$"):
            key = key[1:]
        value = ctx.get(key)
        fields = params.get("fields", {})
        branch = fields.get(str(value)) if isinstance(fields, dict) else None
        if branch is None and isinstance(fields, dict):
            branch = fields.get(str(value).lower())
        if branch is None:
            branch = params.get("default")
        if branch is None:
            raise MalformedPacket("no switch branch", compare_to=key, value=value)
        return self.read_type(branch, reader, ctx, state, direction)

    def _write_switch(
        self,
        params: dict[str, Any],
        writer: PacketWriter,
        value: Any,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        key = str(params.get("compareTo", ""))
        while key.startswith("../"):
            key = key[3:]
        if key.startswith("$"):
            key = key[1:]
        current = ctx.get(key)
        fields = params.get("fields", {})
        branch = fields.get(str(current)) if isinstance(fields, dict) else None
        if branch is None and isinstance(fields, dict):
            branch = fields.get(str(current).lower())
        if branch is None:
            branch = params.get("default")
        if branch is None:
            raise MalformedPacket("no switch branch", compare_to=key, value=current)
        self.write_type(branch, writer, value, ctx, state, direction)

    @staticmethod
    def _read_bitfield(params: list[dict[str, Any]], reader: PacketReader) -> dict[str, int]:
        total = sum(int(entry["size"]) for entry in params)
        if total <= 0:
            return {str(entry["name"]): 0 for entry in params}
        size = (total + 7) // 8
        packed = int.from_bytes(reader.read_bytes(size), "big") >> (size * 8 - total)
        result: dict[str, int] = {}
        remaining = total
        for entry in params:
            width = int(entry["size"])
            remaining -= width
            value = (packed >> remaining) & ((1 << width) - 1)
            if entry.get("signed", False) and value & (1 << (width - 1)):
                value -= 1 << width
            result[str(entry["name"])] = value
        return result

    @staticmethod
    def _write_bitfield(params: list[dict[str, Any]], writer: PacketWriter, value: Any) -> None:
        if not isinstance(value, dict):
            if all(hasattr(value, str(entry["name"])) for entry in params):
                value = {str(entry["name"]): getattr(value, str(entry["name"])) for entry in params}
            else:
                raise TypeError("bitfield value must be a dict")
        total = sum(int(entry["size"]) for entry in params)
        packed = 0
        remaining = total
        for entry in params:
            width = int(entry["size"])
            remaining -= width
            raw = int(value.get(str(entry["name"]), 0)) & ((1 << width) - 1)
            packed |= raw << remaining
        size = (total + 7) // 8
        writer.write_bytes((packed << (size * 8 - total)).to_bytes(size, "big"))

    def _read_bitflags(
        self, params: Any, reader: PacketReader, ctx: Ctx, state: str, direction: str
    ) -> dict[str, bool]:
        if isinstance(params, dict):
            value = int(self.read_type(params.get("type", "varint"), reader, ctx, state, direction))
            names = [str(flag) for flag in params.get("flags", [])]
            return {name: bool((value >> index) & 1) for index, name in enumerate(names)}
        flags: list[dict[str, Any]] = list(params or [])
        total = sum(int(flag["size"]) for flag in flags)
        packed = int.from_bytes(reader.read_bytes((total + 7) // 8), "big")
        packed >>= ((total + 7) // 8) * 8 - total
        result: dict[str, bool] = {}
        remaining = total
        for flag in flags:
            width = int(flag["size"])
            remaining -= width
            result[str(flag["name"])] = bool((packed >> remaining) & ((1 << width) - 1))
        return result

    def _write_bitflags(
        self,
        params: Any,
        writer: PacketWriter,
        value: Any,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        if not isinstance(value, dict):
            raise TypeError("bitflags value must be a dict")
        if isinstance(params, dict):
            names = [str(flag) for flag in params.get("flags", [])]
            packed = 0
            for index, name in enumerate(names):
                if value.get(name):
                    packed |= 1 << index
            self.write_type(params.get("type", "varint"), writer, packed, ctx, state, direction)
            return
        flags: list[dict[str, Any]] = list(params or [])
        total = sum(int(flag["size"]) for flag in flags)
        packed = 0
        remaining = total
        for flag in flags:
            width = int(flag["size"])
            remaining -= width
            if value.get(str(flag["name"])):
                packed |= ((1 << width) - 1) << remaining
        size = (total + 7) // 8
        writer.write_bytes((packed << (size * 8 - total)).to_bytes(size, "big"))

    def _read_metadata_loop(
        self, params: Any, reader: PacketReader, ctx: Ctx, state: str, direction: str
    ) -> Any:
        if isinstance(params, dict) and "type" in params and int(params.get("endVal", 255)) != 127:
            end = int(params.get("endVal", 0xFF))
            values: list[Any] = []
            while True:
                header = reader.read_u8()
                if header == end:
                    return values
                reader.unread_bytes(bytes((header,)))
                values.append(self.read_type(params["type"], reader, ctx, state, direction))
        return _LEGACY_METADATA.read(reader, ctx)

    def _write_metadata_loop(
        self,
        params: Any,
        writer: PacketWriter,
        value: Any,
        ctx: Ctx,
        state: str,
        direction: str,
    ) -> None:
        if isinstance(params, dict) and "type" in params and int(params.get("endVal", 255)) != 127:
            end = int(params.get("endVal", 0xFF))
            for item in value:
                self.write_type(params["type"], writer, item, ctx, state, direction)
            writer.write_u8(end)
            return
        _LEGACY_METADATA.write(writer, value, ctx)
