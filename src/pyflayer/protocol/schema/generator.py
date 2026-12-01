"""Ahead-of-time Python code generator for ProtoDef schemas.

The generator turns one version/state/direction into a Python module containing a function per
packet. Containers, arrays, switches, options and bitfields become ordinary Python control flow;
leaf codecs (NBT, slots, entity metadata) are shared from :mod:`pyflayer.protocol.schema.runtime`.
Generated modules are imported normally at runtime, so no JSON parsing or schema compilation
happens on the hot path.

Generation is intentionally conservative: a type the generator does not understand raises
:class:`~pyflayer.errors.UnsupportedType` instead of emitting plausible-looking wrong bytes.

CLI:
    python tools/generate_codecs.py --version 1.8.9
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from pyflayer.data.features import Features
from pyflayer.data.loader import McData, ProtocolSchema
from pyflayer.errors import UnsupportedType
from pyflayer.protocol.protodef import packet_mappings, packet_specs

__all__ = ["generate_module", "write_version"]

_PRIMITIVES = {
    "u8",
    "i8",
    "u16",
    "i16",
    "u32",
    "i32",
    "u64",
    "i64",
    "f32",
    "f64",
    "bool",
    "varint",
    "varlong",
    "UUID",
}


def _int_key(key: object) -> int:
    text = str(key).strip()
    try:
        return int(text, 0)
    except ValueError:
        return int(text, 10)


def _sanitize(name: str) -> str:
    cleaned = re.sub(r"[^0-9a-zA-Z_]", "_", name)
    return f"_{cleaned}" if cleaned[:1].isdigit() else cleaned


class _Emitter:
    """Emits one generated module."""

    def __init__(
        self,
        protocol: ProtocolSchema,
        features: Features,
        state: str,
        direction: str,
        *,
        version_name: str,
    ) -> None:
        self.protocol = protocol
        self.features = features
        self.state = state
        self.direction = direction
        self.version_name = version_name
        self.lines: list[str] = []
        self.functions: list[str] = []
        self.constants: list[str] = []
        self._temp = 0

    # ------------------------------------------------------------------ utilities
    def _name(self, prefix: str) -> str:
        self._temp += 1
        return f"_{prefix}{self._temp}"

    def _line(self, indent: int, text: str) -> None:
        self.lines.append("    " * indent + text)

    def _constant(self, value: Any, prefix: str) -> str:
        name = self._name(prefix)
        self.constants.append(f"{name} = {value!r}")
        return name

    def _resolve(self, spec: Any) -> tuple[str, Any]:
        """Return ``(kind, payload)`` for a specification.

        Kinds are ``named``, ``native`` and ``spec`` (a resolved non-native list specification).
        """
        if isinstance(spec, str):
            return "named", spec
        if isinstance(spec, (list, tuple)) and spec:
            name = spec[0]
            params = spec[1] if len(spec) > 1 else None
            if not isinstance(name, str):
                raise UnsupportedType("unsupported protodef type head", type_name=repr(name))
            declared = self.protocol.types(self.state, self.direction).get(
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
                    return "spec", ["switch", body]
                return "spec", declared
            return "native", (name, params)
        raise UnsupportedType("unsupported protodef type", type_name=repr(spec))

    # ------------------------------------------------------------------ read
    def read(self, spec: Any, target: str, ctx: str, indent: int) -> None:
        """Emit code assigning ``spec``'s decoded value to ``target``."""
        kind, payload = self._resolve(spec)
        if kind == "named":
            self._read_named(str(payload), target, ctx, indent)
            return
        if kind == "native":
            name, params = payload
            self._read_native(name, params, target, ctx, indent)
            return
        self._read_spec(payload, target, ctx, indent)

    def _read_named(self, name: str, target: str, ctx: str, indent: int) -> None:
        if name == "slot":
            self._line(indent, f"{target} = _rt.read_slot(r, FEATURES)")
            return
        local = self.protocol.types(self.state, self.direction)
        if name in local:
            self._read_spec(local[name], target, ctx, indent)
            return
        spec = self.protocol.global_types.get(name)
        if spec is not None and spec != "native":
            self._read_spec(spec, target, ctx, indent)
            return
        self._read_native(name, None, target, ctx, indent)

    def _read_spec(self, spec: Any, target: str, ctx: str, indent: int) -> None:
        kind, payload = self._resolve(spec)
        if kind == "named":
            self._read_named(str(payload), target, ctx, indent)
        elif kind == "native":
            name, params = payload
            self._read_native(name, params, target, ctx, indent)
        else:
            raise UnsupportedType("nested specification resolution failed", type_name=repr(spec))

    def _read_expr(self, spec: Any) -> str | None:
        """An expression for ``spec`` when it is a simple primitive, else ``None``."""
        if not isinstance(spec, str) or spec not in _PRIMITIVES:
            return None
        if spec == "UUID":
            return "r.read_uuid()"
        return f"r.read_{spec}()"

    def _read_native(self, name: str, params: Any, target: str, ctx: str, indent: int) -> None:
        p: dict[str, Any] = params if isinstance(params, dict) else {}
        if name in _PRIMITIVES:
            self._line(indent, f"{target} = {self._read_expr(name)}")
            return
        if name == "void":
            self._line(indent, f"{target} = None")
            return
        if name in {"pstring", "string"}:
            max_chars = int(p.get("maxLength", 32767))
            count_type = p.get("countType", "varint")
            if count_type == "varint":
                self._line(indent, f"{target} = r.read_string({max_chars})")
            else:
                count = self._name("count")
                self.read(count_type, count, ctx, indent)
                self._line(
                    indent,
                    f"{target} = r.read_string_bytes({count}, max_chars={max_chars})",
                )
            return
        if name == "buffer":
            count_type = p.get("countType", "varint")
            count = self._name("count")
            if count_type == "varint":
                self._line(indent, f"{count} = r.read_varint()")
            else:
                self.read(count_type, count, ctx, indent)
            self._line(indent, f"if {count} < 0:")
            self._line(indent + 1, "raise _rt.MalformedPacket('negative buffer length')")
            self._line(indent, f"{target} = r.read_bytes({count})")
            return
        if name == "restBuffer":
            self._line(indent, f"{target} = r.read_remaining()")
            return
        if name == "array":
            self._read_array(p, target, ctx, indent)
            return
        if name == "container":
            self._read_container(params, target, ctx, indent)
            return
        if name == "switch":
            self._read_switch(p, target, ctx, indent)
            return
        if name == "option":
            inner = p.get("type") if isinstance(params, dict) else params
            if inner is None:
                inner = "void"
            self._line(indent, f"{target} = None")
            self._line(indent, "if r.read_bool():")
            self.read(inner, target, ctx, indent + 1)
            return
        if name == "bitfield":
            fields = tuple(
                (str(entry["name"]), int(entry["size"]), bool(entry.get("signed", False)))
                for entry in (params or [])
            )
            const = self._constant(fields, "bits")
            self._line(indent, f"{target} = _rt.read_bitfield(r, {const})")
            return
        if name == "bitflags":
            if isinstance(params, dict):
                raise UnsupportedType(
                    "generated bitflags-dict form is not implemented",
                    type_name="bitflags",
                    hint="extend protocol/schema/generator.py",
                )
            flag_fields = tuple((str(flag["name"]), int(flag["size"])) for flag in (params or []))
            const = self._constant(flag_fields, "flags")
            self._line(indent, f"{target} = _rt.read_bitflags_table(r, {const})")
            return
        if name == "mapper":
            inner = p.get("type", "varint")
            number = self._name("number")
            self.read(inner, number, ctx, indent)
            mappings = p.get("mappings", {})
            mapping = (
                {_int_key(key): value for key, value in mappings.items()}
                if isinstance(mappings, dict)
                else {}
            )
            const = self._constant(mapping, "map")
            self._line(indent, f"{target} = {const}.get({number}, {number})")
            return
        if name in {"nbt", "optionalNbt", "anonymousNbt"}:
            if name == "optionalNbt":
                self._line(indent, f"{target} = None")
                self._line(indent, "if r.read_bool():")
                self._line(indent + 1, f"{target} = _rt.read_nbt_value(r, named=True)")
                return
            self._line(
                indent,
                f"{target} = _rt.read_nbt_value(r, named={name != 'anonymousNbt'})",
            )
            return
        if name == "position":
            self._line(
                indent,
                f"{target} = r.read_position(packed_xzy=FEATURES.position_packed_xzy)",
            )
            return
        if name == "slot":
            self._line(indent, f"{target} = _rt.read_slot(r, FEATURES)")
            return
        if name == "entityMetadataLoop":
            if (
                isinstance(params, dict)
                and "type" in params
                and int(params.get("endVal", 255)) != 127
            ):
                end = int(params.get("endVal", 0xFF))
                items = self._name("items")
                header = self._name("header")
                item = self._name("item")
                self._line(indent, f"{items} = []")
                self._line(indent, "while True:")
                self._line(indent + 1, f"{header} = r.read_u8()")
                self._line(indent + 1, f"if {header} == {end}:")
                self._line(indent + 2, "break")
                self._line(indent + 1, f"r.unread_bytes(bytes(({header},)))")
                self._line(indent + 1, f"{item} = None")
                self.read(params["type"], item, ctx, indent + 1)
                self._line(indent + 1, f"{items}.append({item})")
                self._line(indent, f"{target} = {items}")
                return
            self._line(indent, f"{target} = _rt.read_entity_metadata(r, {ctx})")
            return
        if name == "anonOptionalNbt":
            self._line(indent, f"{target} = None")
            self._line(indent, "if r.read_bool():")
            self._line(indent + 1, f"{target} = _rt.read_nbt_value(r, named=False)")
            return
        raise UnsupportedType(
            f"generated codecs do not implement protodef type {name!r}",
            type_name=name,
            state=self.state,
            direction=self.direction,
            hint="extend protocol/schema/generator.py",
        )

    def _read_array(self, p: dict[str, Any], target: str, ctx: str, indent: int) -> None:
        length = self._name("n")
        if "countType" in p:
            self.read(p["countType"], length, ctx, indent)
        elif "count" in p:
            count = p["count"]
            if isinstance(count, int):
                self._line(indent, f"{length} = {count}")
            elif isinstance(count, str):
                self._line(indent, f"{length} = {ctx}.get({count!r})")
                self._line(indent, f"if not isinstance({length}, int):")
                self._line(
                    indent + 1,
                    f"raise _rt.MalformedPacket('array count field is missing', field={count!r})",
                )
            else:
                self.read(count, length, ctx, indent)
        else:
            self._line(indent, f"{length} = r.read_varint()")
        items = self._name("list")
        index = self._name("i")
        item = self._name("item")
        self._line(indent, f"{items} = []")
        self._line(indent, f"if {length} < 0:")
        self._line(indent + 1, "raise _rt.MalformedPacket('negative array length')")
        self._line(indent, f"for {index} in range({length}):")
        self._line(indent + 1, f"{item} = None")
        self.read(p.get("type", "u8"), item, ctx, indent + 1)
        self._line(indent + 1, f"{items}.append({item})")
        self._line(indent, f"{target} = {items}")

    def _read_container(self, p: Any, target: str, ctx: str, indent: int) -> None:
        local = self._name("ctx")
        result = self._name("out")
        self._line(indent, f"{local} = dict({ctx})")
        self._line(indent, f"{result} = {{}}")
        for entry in p if isinstance(p, list) else []:
            spec = entry.get("type")
            field_name = entry.get("name")
            if entry.get("anon", False):
                tmp = self._name("anon")
                self.read(spec, tmp, local, indent)
                self._line(indent, f"if isinstance({tmp}, dict):")
                self._line(indent + 1, f"{result}.update({tmp})")
                self._line(indent + 1, f"{local}.update({tmp})")
                self._line(indent, "else:")
                self._line(indent + 1, f"{result}[f'__anon_{{len({result})}}'] = {tmp}")
            else:
                self.read(spec, f"{result}[{str(field_name)!r}]", local, indent)
                self._line(indent, f"{local}[{str(field_name)!r}] = {result}[{str(field_name)!r}]")
        self._line(indent, f"{target} = {result}")

    def _read_switch(self, p: dict[str, Any], target: str, ctx: str, indent: int) -> None:
        key = str(p.get("compareTo", ""))
        while key.startswith("../"):
            key = key[3:]
        if key.startswith("$"):
            key = key[1:]
        value = self._name("key")
        self._line(indent, f"{value} = str({ctx}.get({key!r}))")
        fields = p.get("fields", {})
        branches = list(fields.items()) if isinstance(fields, dict) else []
        conditions = [(branch_key, spec, False) for branch_key, spec in branches]
        conditions += [(branch_key, spec, True) for branch_key, spec in branches]
        first = True
        for branch_key, spec, lowered in conditions:
            expr = (
                f"{value}.lower() == {str(branch_key)!r}"
                if lowered
                else f"{value} == {str(branch_key)!r}"
            )
            self._line(indent, f"{'if' if first else 'elif'} {expr}:")
            before = len(self.lines)
            self.read(spec, target, ctx, indent + 1)
            if len(self.lines) == before:
                self._line(indent + 1, "pass")
            first = False
        default = p.get("default")
        if default is not None or first:
            self._line(indent, "else:")
            if default is not None:
                before = len(self.lines)
                self.read(default, target, ctx, indent + 1)
                if len(self.lines) == before:
                    self._line(indent + 1, "pass")
            else:
                self._line(
                    indent + 1,
                    f"raise _rt.MalformedPacket('no switch branch', compare_to={key!r})",
                )

    # ------------------------------------------------------------------ write
    def write(self, spec: Any, value: str, ctx: str, indent: int) -> None:
        """Emit code writing ``value`` according to ``spec``."""
        kind, payload = self._resolve(spec)
        if kind == "named":
            self._write_named(str(payload), value, ctx, indent)
            return
        if kind == "native":
            name, params = payload
            self._write_native(name, params, value, ctx, indent)
            return
        self._write_spec(payload, value, ctx, indent)

    def _write_named(self, name: str, value: str, ctx: str, indent: int) -> None:
        if name == "slot":
            self._line(indent, f"_rt.write_slot({value}, w, FEATURES)")
            return
        local = self.protocol.types(self.state, self.direction)
        if name in local:
            self._write_spec(local[name], value, ctx, indent)
            return
        spec = self.protocol.global_types.get(name)
        if spec is not None and spec != "native":
            self._write_spec(spec, value, ctx, indent)
            return
        self._write_native(name, None, value, ctx, indent)

    def _write_spec(self, spec: Any, value: str, ctx: str, indent: int) -> None:
        kind, payload = self._resolve(spec)
        if kind == "named":
            self._write_named(str(payload), value, ctx, indent)
        elif kind == "native":
            name, params = payload
            self._write_native(name, params, value, ctx, indent)
        else:
            raise UnsupportedType("nested specification resolution failed", type_name=repr(spec))

    def _write_native(self, name: str, params: Any, value: str, ctx: str, indent: int) -> None:
        p: dict[str, Any] = params if isinstance(params, dict) else {}
        if name == "UUID":
            self._line(indent, f"w.write_uuid({value})")
            return
        if name in _PRIMITIVES:
            self._line(indent, f"w.write_{name}({value})")
            return
        if name == "void":
            return
        if name in {"pstring", "string"}:
            max_chars = int(p.get("maxLength", 32767))
            count_type = p.get("countType", "varint")
            if count_type == "varint":
                self._line(indent, f"w.write_string({value}, max_chars={max_chars})")
            else:
                text = self._name("text")
                self._line(indent, f"{text} = str({value})")
                self.write(count_type, f"len({text}.encode('utf-8'))", ctx, indent)
                self._line(indent, f"w.write_string_body({text}, max_chars={max_chars})")
            return
        if name == "buffer":
            data = self._name("data")
            count_type = p.get("countType", "varint")
            self._line(indent, f"{data} = bytes({value})")
            self.write(count_type, f"len({data})", ctx, indent)
            self._line(indent, f"w.write_bytes({data})")
            return
        if name == "restBuffer":
            self._line(indent, f"w.write_bytes(bytes({value}))")
            return
        if name == "array":
            self._write_array(p, value, ctx, indent)
            return
        if name == "container":
            self._write_container(params, value, ctx, indent)
            return
        if name == "switch":
            self._write_switch(p, value, ctx, indent)
            return
        if name == "option":
            inner = p.get("type") if isinstance(params, dict) else params
            if inner is None:
                inner = "void"
            self._line(indent, f"w.write_bool({value} is not None)")
            self._line(indent, f"if {value} is not None:")
            before = len(self.lines)
            self.write(inner, value, ctx, indent + 1)
            if len(self.lines) == before:
                self._line(indent + 1, "pass")
            return
        if name == "bitfield":
            fields = tuple(
                (str(entry["name"]), int(entry["size"]), bool(entry.get("signed", False)))
                for entry in (params or [])
            )
            const = self._constant(fields, "bits")
            self._line(indent, f"_rt.write_bitfield(w, {value}, {const})")
            return
        if name == "bitflags":
            if isinstance(params, dict):
                raise UnsupportedType(
                    "generated bitflags-dict form is not implemented",
                    type_name="bitflags",
                    hint="extend protocol/schema/generator.py",
                )
            flag_fields = tuple((str(flag["name"]), int(flag["size"])) for flag in (params or []))
            const = self._constant(flag_fields, "flags")
            self._line(indent, f"_rt.write_bitflags_table(w, {value}, {const})")
            return
        if name == "mapper":
            mappings = p.get("mappings", {})
            inverse: dict[str, int] = {}
            if isinstance(mappings, dict):
                for key, mapped in mappings.items():
                    inverse.setdefault(str(mapped), _int_key(key))
            const = self._constant(inverse, "imap")
            inner = p.get("type", "varint")
            number = self._name("num")
            self._line(indent, f"if isinstance({value}, str):")
            self._line(indent + 1, f"{number} = _rt.mapper_id({const}, {value})")
            self._line(indent, "else:")
            self._line(indent + 1, f"{number} = int({value})")
            self.write(inner, number, ctx, indent)
            return
        if name in {"nbt", "optionalNbt", "anonymousNbt"}:
            if name == "optionalNbt":
                self._line(indent, f"w.write_bool({value} is not None)")
                self._line(indent, f"if {value} is not None:")
                self._line(indent + 1, f"_rt.write_nbt_value(w, {value}, named=True)")
                return
            self._line(
                indent,
                f"_rt.write_nbt_value(w, {value}, named={name != 'anonymousNbt'})",
            )
            return
        if name == "position":
            self._line(
                indent,
                f"w.write_position({value}, packed_xzy=FEATURES.position_packed_xzy)",
            )
            return
        if name == "slot":
            self._line(indent, f"_rt.write_slot({value}, w, FEATURES)")
            return
        if name == "entityMetadataLoop":
            if (
                isinstance(params, dict)
                and "type" in params
                and int(params.get("endVal", 255)) != 127
            ):
                end = int(params.get("endVal", 0xFF))
                item = self._name("item")
                self._line(indent, f"for {item} in {value}:")
                self.write(params["type"], item, ctx, indent + 1)
                self._line(indent, f"w.write_u8({end})")
                return
            self._line(indent, f"_rt.write_entity_metadata(w, {value}, {ctx})")
            return
        if name == "anonOptionalNbt":
            self._line(indent, f"w.write_bool({value} is not None)")
            self._line(indent, f"if {value} is not None:")
            self._line(indent + 1, f"_rt.write_nbt_value(w, {value}, named=False)")
            return
        raise UnsupportedType(
            f"generated codecs do not implement protodef type {name!r}",
            type_name=name,
            state=self.state,
            direction=self.direction,
            hint="extend protocol/schema/generator.py",
        )

    def _write_array(self, p: dict[str, Any], value: str, ctx: str, indent: int) -> None:
        items = self._name("items")
        item = self._name("item")
        self._line(indent, f"{items} = list({value})")
        if "countType" in p:
            self.write(p["countType"], f"len({items})", ctx, indent)
        elif "count" in p:
            count = p["count"]
            if isinstance(count, str):
                self._line(indent, f"if {ctx}.get({count!r}) != len({items}):")
                self._line(indent + 1, f"{ctx}[{count!r}] = len({items})")
        else:
            self._line(indent, f"w.write_varint(len({items}))")
        self._line(indent, f"for {item} in {items}:")
        self.write(p.get("type", "u8"), item, ctx, indent + 1)

    def _write_container(self, p: Any, value: str, ctx: str, indent: int) -> None:
        local = self._name("ctx")
        self._line(indent, f"{local} = dict({ctx})")
        for entry in p if isinstance(p, list) else []:
            spec = entry.get("type")
            field_name = str(entry.get("name"))
            if entry.get("anon", False):
                self.write(spec, value, local, indent)
                continue
            field_value = self._name("value")
            self._line(indent, f"{field_value} = {value}.get({field_name!r})")
            self.write(spec, field_value, local, indent)
            self._line(indent, f"{local}[{field_name!r}] = {field_value}")

    def _write_switch(self, p: dict[str, Any], value: str, ctx: str, indent: int) -> None:
        key = str(p.get("compareTo", ""))
        while key.startswith("../"):
            key = key[3:]
        if key.startswith("$"):
            key = key[1:]
        current = self._name("key")
        self._line(indent, f"{current} = str({ctx}.get({key!r}))")
        fields = p.get("fields", {})
        branches = list(fields.items()) if isinstance(fields, dict) else []
        conditions = [(branch_key, spec, False) for branch_key, spec in branches]
        conditions += [(branch_key, spec, True) for branch_key, spec in branches]
        first = True
        for branch_key, spec, lowered in conditions:
            expr = (
                f"{current}.lower() == {str(branch_key)!r}"
                if lowered
                else f"{current} == {str(branch_key)!r}"
            )
            self._line(indent, f"{'if' if first else 'elif'} {expr}:")
            before = len(self.lines)
            self.write(spec, value, ctx, indent + 1)
            if len(self.lines) == before:
                self._line(indent + 1, "pass")
            first = False
        default = p.get("default")
        self._line(indent, "else:")
        if default is not None:
            before = len(self.lines)
            self.write(default, value, ctx, indent + 1)
            if len(self.lines) == before:
                self._line(indent + 1, "pass")
        else:
            self._line(
                indent + 1,
                f"raise _rt.MalformedPacket('no switch branch', compare_to={key!r})",
            )

    # ------------------------------------------------------------------ module
    def build(self) -> str:
        ids = packet_mappings(self.protocol, self.state, self.direction)
        specs = packet_specs(self.protocol, self.state, self.direction)
        for packet_name, spec in specs.items():
            self.lines = []
            fn = f"_decode_{_sanitize(packet_name)}"
            self._line(0, f"def {fn}(r: _rt.PacketReader, ctx: dict[str, Any]) -> Any:")
            self.read(spec, "_fields", "ctx", 1)
            self._line(1, "return _fields")
            self._line(0, "")
            self._line(0, "")
            self._line(
                0, f"def _encode_{_sanitize(packet_name)}(w: _rt.PacketWriter, value: Any) -> None:"
            )
            self.write(spec, "value", "{}", 1)
            self._line(0, "")
            self._line(0, "")
            self._line(0, f"DECODERS[{packet_name!r}] = {fn}")
            self._line(0, f"ENCODERS[{packet_name!r}] = _encode_{_sanitize(packet_name)}")
            self._line(0, "")
            self.functions.extend(self.lines)
        header = [
            '"""Generated by tools/generate_codecs.py. Do not edit by hand."""',
            "",
            "from __future__ import annotations",
            "",
            "from typing import Any",
            "",
            "from pyflayer.data.features import Features",
            "from pyflayer.protocol.schema import runtime as _rt",
            "",
            f"STATE = {self.state!r}",
            f"DIRECTION = {self.direction!r}",
            f"FEATURES = Features.for_version({self.version_name!r})",
            "",
            f"ID_MAP: dict[int, str] = {dict(sorted(ids.items()))!r}",
            f"NAME_MAP: dict[str, int] = { {name: packet_id for packet_id, name in ids.items()}!r}",
            "",
            "DECODERS: dict[str, Any] = {}",
            "ENCODERS: dict[str, Any] = {}",
            "",
        ]
        constants = "\n".join(self.constants)
        footer = [
            "",
            "def decode(payload: bytes, *, strict: bool = True) -> tuple[str, dict[str, Any]]:",
            "    r = _rt.PacketReader(payload, features=FEATURES)",
            "    packet_id = r.read_varint()",
            "    name = ID_MAP.get(packet_id)",
            "    if name is None:",
            "        raise _rt.unknown_packet(packet_id, payload[r.tell():], STATE, DIRECTION)",
            "    fields = DECODERS[name](r, {})",
            "    r.ensure_finished(strict=strict)",
            "    if not isinstance(fields, dict):",
            "        raise _rt.MalformedPacket('packet fields must decode to a dict')",
            "    return name, fields",
            "",
            "",
            "def encode(name: str, fields: dict[str, Any]) -> bytes:",
            "    encoder = ENCODERS.get(name)",
            "    if encoder is None:",
            "        raise _rt.unknown_name(name)",
            "    w = _rt.PacketWriter(features=FEATURES)",
            "    w.write_varint(NAME_MAP[name])",
            "    encoder(w, fields)",
            "    return w.to_bytes()",
            "",
        ]
        return (
            "\n".join(header)
            + "\n"
            + constants
            + "\n\n"
            + "\n".join(self.functions)
            + "\n"
            + "\n".join(footer)
        )


def generate_module(
    protocol: ProtocolSchema,
    features: Features,
    state: str,
    direction: str,
    *,
    version_name: str,
) -> str:
    """Generate one module for a state/direction."""
    return _Emitter(protocol, features, state, direction, version_name=version_name).build()


def _module_filename(state: str, direction: str) -> str:
    return f"{_sanitize(state)}_{_sanitize(direction)}.py"


def _package_name(version_key: str) -> str:
    cleaned = re.sub(r"[^0-9a-zA-Z_]", "_", version_key).lstrip("_")
    return f"v{cleaned}"


def write_version(mc: McData, out_dir: Path) -> list[Path]:
    """Generate every state/direction for one version into ``out_dir``."""
    package = out_dir / _package_name(mc.version.key)
    package.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    modules: dict[str, dict[str, str]] = {}
    for state in mc.protocol.states:
        for direction in mc.protocol.states[state]:
            if not packet_specs(mc.protocol, state, direction):
                continue
            source = generate_module(
                mc.protocol,
                mc.features,
                state,
                direction,
                version_name=mc.version.display_name,
            )
            path = package / _module_filename(state, direction)
            path.write_text(source, encoding="utf-8")
            written.append(path)
            modules.setdefault(state, {})[direction] = path.stem
    init = package / "__init__.py"
    init.write_text(
        '"""Generated protocol codecs (do not edit)."""\n\n'
        "from __future__ import annotations\n\n"
        "from importlib import import_module\n"
        "from types import ModuleType\n\n"
        f"MODULES: dict[str, dict[str, str]] = {modules!r}\n\n\n"
        "def module_for(state: str, direction: str) -> ModuleType:\n"
        '    return import_module(f".{MODULES[state][direction]}", __package__)\n',
        encoding="utf-8",
    )
    written.append(init)
    return written
