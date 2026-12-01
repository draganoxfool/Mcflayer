"""Runtime backends for the protocol registry.

``compiled`` (the default) builds codec objects once from the schema. ``generated`` imports the
checked-in ahead-of-time modules, and ``interpreted`` walks the schema on every call. All three
expose the same small surface so :class:`~pyflayer.protocol.registry.PacketRegistry` can switch
between them.

Examples:
    >>> from pyflayer.data import McData
    >>> from pyflayer.protocol.registry import PacketRegistry
    >>> registry = PacketRegistry(McData.load("1.8.9"), backend="generated")
    >>> registry.packet_names("play", "toServer")[0]
    'keep_alive'
"""

from __future__ import annotations

from typing import Any, Protocol

from pyflayer.data.loader import ProtocolSchema
from pyflayer.errors import MissingRegistryEntry
from pyflayer.protocol.protodef import Packet, packet_mappings
from pyflayer.protocol.schema.interpreter import SchemaInterpreter

__all__ = ["BACKENDS", "CodecSet", "GeneratedCodec", "InterpreterCodec"]


class CodecSet(Protocol):
    """The surface a registry backend must provide for one state/direction."""

    ids: dict[int, str]
    names: dict[str, int]

    def decode(self, payload: bytes, *, strict: bool = True) -> Packet: ...

    def encode(self, name: str, fields: dict[str, Any]) -> bytes: ...

    def __contains__(self, name: object) -> bool: ...


class GeneratedCodec:
    """Adapter around one generated ``state_direction`` module."""

    __slots__ = ("direction", "ids", "module", "names", "state")

    def __init__(self, module: Any, state: str, direction: str) -> None:
        self.module = module
        self.state = state
        self.direction = direction
        self.ids = dict(module.ID_MAP)
        self.names = dict(module.NAME_MAP)

    def decode(self, payload: bytes, *, strict: bool = True) -> Packet:
        name, fields = self.module.decode(payload, strict=strict)
        return Packet(name, fields, self.state, self.direction, raw_len=len(payload))

    def encode(self, name: str, fields: dict[str, Any]) -> bytes:
        return bytes(self.module.encode(name, fields))

    def __contains__(self, name: object) -> bool:
        return name in self.names


class InterpreterCodec:
    """Adapter around :class:`SchemaInterpreter` for one state/direction."""

    __slots__ = ("direction", "ids", "interpreter", "names", "state")

    def __init__(self, interpreter: SchemaInterpreter, state: str, direction: str) -> None:
        self.interpreter = interpreter
        self.state = state
        self.direction = direction
        self.ids = dict(packet_mappings(interpreter.protocol, state, direction))
        self.names = {name: packet_id for packet_id, name in self.ids.items()}

    def decode(self, payload: bytes, *, strict: bool = True) -> Packet:
        return self.interpreter.decode(self.state, self.direction, payload, strict=strict)

    def encode(self, name: str, fields: dict[str, Any]) -> bytes:
        return self.interpreter.encode(self.state, self.direction, name, fields)

    def __contains__(self, name: object) -> bool:
        return name in self.names


#: Values accepted by ``PacketRegistry(backend=...)``.
BACKENDS = ("compiled", "generated", "interpreted")


def generated_codec(version_key: str, state: str, direction: str) -> GeneratedCodec:
    """Import the generated module for a version key/state/direction."""
    from pyflayer.protocol.generated import for_version

    package = for_version(version_key)
    module_name = package.MODULES.get(state, {}).get(direction)
    if module_name is None:
        raise MissingRegistryEntry(
            f"no generated module for {state}/{direction}",
            registry="generated",
            key=(version_key, state, direction),
        )
    return GeneratedCodec(package.module_for(state, direction), state, direction)


def interpreted_codec(
    protocol: ProtocolSchema, features: Any, state: str, direction: str
) -> InterpreterCodec:
    """Build an interpreted codec for one state/direction."""
    interpreter = SchemaInterpreter(protocol, features)
    return InterpreterCodec(interpreter, state, direction)
