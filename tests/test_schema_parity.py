"""Parity between the three protocol backends.

For every 1.8.9 packet we synthesise a valid value, encode it with the existing
compile-on-first-use codec, then require the generated module and the interpreted fallback to:

* produce the same bytes when encoding the same value;
* decode those bytes to the same fields;
* re-encode the decoded fields to the same bytes.

Truncated and random inputs must also agree: either every backend decodes, or every backend raises
a protocol error. This is the Phase 3 gate that lets the generated codecs replace the old path for
1.8.9 without changing behaviour.
"""

from __future__ import annotations

import random
import uuid
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from pyflayer.data import McData
from pyflayer.errors import ProtocolError
from pyflayer.models.items import ItemStack
from pyflayer.protocol.generated import for_version
from pyflayer.protocol.protodef import packet_specs
from pyflayer.protocol.registry import PacketRegistry
from pyflayer.protocol.schema.interpreter import SchemaInterpreter

STATES = ("handshaking", "status", "login", "play")
DIRECTIONS = ("toClient", "toServer")


class _Sampler:
    """Build a valid-looking value for a protodef specification."""

    def __init__(self, mc: McData) -> None:
        self.mc = mc
        self.protocol = mc.protocol
        self.state = "play"
        self.direction = "toClient"

    def sample(self, spec: Any, ctx: dict[str, Any]) -> Any:
        if isinstance(spec, str):
            return self._named(spec, ctx)
        name = spec[0]
        params = spec[1] if len(spec) > 1 else None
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
                return self.sample(["switch", body], ctx)
            return self.sample(declared, ctx)
        return self._native(name, params, ctx)

    def _named(self, name: str, ctx: dict[str, Any]) -> Any:
        if name == "slot":
            return ItemStack()
        local = self.protocol.types(self.state, self.direction)
        if name in local:
            return self.sample(local[name], ctx)
        spec = self.protocol.global_types.get(name)
        if spec is not None and spec != "native":
            return self.sample(spec, ctx)
        return self._native(name, None, ctx)

    def _native(self, name: str, params: Any, ctx: dict[str, Any]) -> Any:
        p: dict[str, Any] = params if isinstance(params, dict) else {}
        if name in {"u8", "u16", "u32", "i8", "i16", "i32", "i64", "u64", "varint"}:
            return 1
        if name == "varlong":
            return 2
        if name in {"f32", "f64"}:
            return 1.5
        if name == "bool":
            return True
        if name == "UUID":
            return uuid.UUID(int=1)
        if name in {"pstring", "string"}:
            return "x"
        if name == "buffer":
            return b"\x01"
        if name == "restBuffer":
            return b"\x01"
        if name == "void":
            return None
        if name == "array":
            count = p.get("count")
            length = count if isinstance(count, int) else 0
            return [self.sample(p.get("type", "u8"), ctx) for _ in range(length)]
        if name == "container":
            local = dict(ctx)
            result: dict[str, Any] = {}
            for entry in params if isinstance(params, list) else []:
                value = self.sample(entry.get("type"), local)
                if entry.get("anon", False):
                    if isinstance(value, dict):
                        result.update(value)
                        local.update(value)
                    else:
                        result[f"__anon_{len(result)}"] = value
                else:
                    result[str(entry.get("name"))] = value
                    local[str(entry.get("name"))] = value
            return result
        if name == "switch":
            key = str(p.get("compareTo", ""))
            while key.startswith("../"):
                key = key[3:]
            if key.startswith("$"):
                key = key[1:]
            fields = p.get("fields", {})
            branches = list(fields.items()) if isinstance(fields, dict) else []
            current = ctx.get(key)
            chosen = None
            for branch_key, branch_spec in branches:
                if str(current) == branch_key or str(current).lower() == branch_key.lower():
                    chosen = branch_spec
                    break
            if chosen is None:
                chosen = p.get("default")
            if chosen is None and branches:
                chosen = branches[0][1]
            if chosen is None:
                raise AssertionError(f"switch {key} has no branch")
            return self.sample(chosen, ctx)
        if name == "option":
            return None
        if name == "bitfield":
            return {str(entry["name"]): 0 for entry in (params or [])}
        if name == "bitflags":
            if isinstance(params, dict):
                return 0
            return {str(flag["name"]): False for flag in (params or [])}
        if name == "mapper":
            mappings = p.get("mappings", {})
            if isinstance(mappings, dict) and mappings:
                return next(iter(mappings.values()))
            return 0
        if name in {"nbt", "optionalNbt", "anonymousNbt"}:
            return None if name == "optionalNbt" else {}
        if name == "position":
            return {"x": 0, "y": 0, "z": 0}
        if name == "slot":
            return ItemStack()
        if name == "entityMetadataLoop":
            if isinstance(params, dict) and "type" in params:
                return []
            return {}
        if name == "anonOptionalNbt":
            return None
        raise AssertionError(f"sampler does not know {name}")


@pytest.fixture(scope="module")
def mc() -> McData:
    return McData.load("1.8.9")


@pytest.fixture(scope="module")
def registry(mc: McData) -> PacketRegistry:
    return PacketRegistry(mc)


@pytest.fixture(scope="module")
def interpreter(mc: McData) -> SchemaInterpreter:
    return SchemaInterpreter(mc.protocol, mc.features)


@pytest.fixture(scope="module")
def sampler(mc: McData) -> _Sampler:
    return _Sampler(mc)


def _packets(mc: McData) -> list[tuple[str, str, str]]:
    return [
        (state, direction, name)
        for state in STATES
        for direction in DIRECTIONS
        for name in packet_specs(mc.protocol, state, direction)
    ]


def test_generated_modules_exist_for_every_non_empty_state(mc: McData) -> None:
    package = for_version("1.8")
    for state in STATES:
        for direction in DIRECTIONS:
            if packet_specs(mc.protocol, state, direction):
                assert package.MODULES[state][direction]


def test_every_packet_parity(
    mc: McData,
    registry: PacketRegistry,
    interpreter: SchemaInterpreter,
    sampler: _Sampler,
) -> None:
    package = for_version("1.8")
    checked = 0
    for state, direction, name in _packets(mc):
        spec = packet_specs(mc.protocol, state, direction)[name]
        sampler.state, sampler.direction = state, direction
        value = sampler.sample(spec, {})
        expected = registry.encode(state, direction, name, value)
        generated = package.module_for(state, direction)
        generated_bytes = generated.encode(name, value)
        interpreted_bytes = interpreter.encode(state, direction, name, value)
        assert generated_bytes == expected, f"{state}/{direction}/{name} generated encode"
        assert interpreted_bytes == expected, f"{state}/{direction}/{name} interpreted encode"

        reference = registry.decode(state, direction, expected)
        gen_name, gen_fields = generated.decode(expected)
        interp = interpreter.decode(state, direction, expected)
        assert gen_name == interp.name == reference.name == name
        assert gen_fields == interp.fields == reference.fields, (
            f"{state}/{direction}/{name} decoded fields differ"
        )
        assert generated.encode(name, gen_fields) == expected
        assert interpreter.encode(state, direction, name, interp.fields) == expected
        checked += 1
    assert checked > 100


def test_truncation_parity(
    mc: McData,
    registry: PacketRegistry,
    interpreter: SchemaInterpreter,
    sampler: _Sampler,
) -> None:
    package = for_version("1.8")
    for state, direction, name in _packets(mc):
        spec = packet_specs(mc.protocol, state, direction)[name]
        sampler.state, sampler.direction = state, direction
        payload = registry.encode(state, direction, name, sampler.sample(spec, {}))
        generated = package.module_for(state, direction)
        for cut in range(len(payload)):
            truncated = payload[:cut]
            outcomes: list[tuple[str, Any]] = []
            for label, decode in (
                (
                    "registry",
                    lambda s=state, d=direction, p=truncated: registry.decode(s, d, p),
                ),
                ("generated", lambda g=generated, p=truncated: g.decode(p)),
                (
                    "interpreted",
                    lambda s=state, d=direction, p=truncated: interpreter.decode(s, d, p),
                ),
            ):
                try:
                    result = decode()
                except ProtocolError:
                    outcomes.append((label, "error"))
                else:
                    normalized = (
                        result if isinstance(result, tuple) else (result.name, result.fields)
                    )
                    outcomes.append((label, normalized))
            assert len({str(outcome) for _, outcome in outcomes}) == 1, (
                f"{state}/{direction}/{name} cut={cut} disagree: {outcomes}"
            )


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(data=st.binary(min_size=0, max_size=48))
def test_fuzzed_bytes_never_hang_and_backends_agree(data: bytes) -> None:
    mc = McData.load("1.8.9")
    registry = PacketRegistry(mc)
    interpreter = SchemaInterpreter(mc.protocol, mc.features)
    package = for_version("1.8")
    for state, direction in (("play", "toServer"), ("play", "toClient")):
        generated = package.module_for(state, direction)
        outcomes: list[tuple[str, Any]] = []
        for label, decode in (
            (
                "registry",
                lambda s=state, d=direction, p=data: registry.decode(s, d, p, strict=False),
            ),
            ("generated", lambda g=generated, p=data: g.decode(p, strict=False)),
            (
                "interpreted",
                lambda s=state, d=direction, p=data: interpreter.decode(s, d, p, strict=False),
            ),
        ):
            try:
                result = decode()
            except ProtocolError:
                outcomes.append((label, "error"))
            else:
                normalized = result if isinstance(result, tuple) else (result.name, result.fields)
                outcomes.append((label, normalized))
        assert len({str(outcome) for _, outcome in outcomes}) == 1, outcomes


def test_generated_and_interpreted_agree_on_random_valid_packets(
    mc: McData,
    registry: PacketRegistry,
    interpreter: SchemaInterpreter,
    sampler: _Sampler,
) -> None:
    """A larger deterministic sweep than the per-packet check, with seeded variants."""
    rng = random.Random(0)
    package = for_version("1.8")
    for _ in range(50):
        state, direction, name = rng.choice(_packets(mc))
        spec = packet_specs(mc.protocol, state, direction)[name]
        sampler.state, sampler.direction = state, direction
        value = sampler.sample(spec, {})
        payload = registry.encode(state, direction, name, value)
        generated = package.module_for(state, direction)
        assert generated.decode(payload)[1] == interpreter.decode(state, direction, payload).fields
        assert generated.encode(name, value) == payload


@pytest.mark.parametrize("backend", ["generated", "interpreted"])
def test_registry_backends_match_compiled(mc: McData, sampler: _Sampler, backend: str) -> None:
    reference = PacketRegistry(mc)
    candidate = PacketRegistry(mc, backend=backend)
    for state, direction, name in _packets(mc):
        assert candidate.packet_id(state, direction, name) == reference.packet_id(
            state, direction, name
        )
        spec = packet_specs(mc.protocol, state, direction)[name]
        sampler.state, sampler.direction = state, direction
        value = sampler.sample(spec, {})
        expected = reference.encode(state, direction, name, value)
        assert candidate.encode(state, direction, name, value) == expected
        decoded = candidate.decode(state, direction, expected)
        assert decoded.name == name
        assert decoded.fields == reference.decode(state, direction, expected).fields
