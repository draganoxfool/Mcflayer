"""Feature flags for version-gated protocol and data differences (ADR-7).

Protocol code must not scatter ``if version >= ...`` checks; it asks a :class:`Features` instance
instead. The boundaries are data, not literals: boolean protocol features and their minimum
protocol come from ``data/pc/common/features.json``, and physics feature names come from the
vendored copy of ``prismarine-physics``'s ``features.json``.

``minecraft-data`` itself does not ship a ``features.json``; the protocol boundary table is curated
from verified protocol layouts (see ``docs/versions/research.md``), while the physics table is the
canonical Prismarine source.

Examples:
    >>> Features.for_version("1.8.9").position_packed_xzy
    False
    >>> Features.for_version("1.20.4").position_packed_xzy
    True
    >>> Features.for_version("1.8.9").supports("climbUsingJump")
    False
    >>> Features.for_version("1.20.4").supports("climbUsingJump")
    True
"""

from __future__ import annotations

import json
from dataclasses import dataclass, fields
from functools import lru_cache
from pathlib import Path
from typing import Any

from pyflayer.data.paths import default_data_dir
from pyflayer.data.versions import version_key
from pyflayer.errors import DataError

__all__ = ["Features"]

_BOOLEAN_FEATURES = (
    "position_packed_xzy",
    "network_nbt_nameless",
    "slot_item_id_varint",
    "item_components",
    "block_state_ids",
    "configuration_state",
    "chunk_batches",
    "palette_non_spanning",
    "login_start_uuid",
    "compression_supported",
    "teleport_confirm",
    "tick_end",
    "chunk_data_no_length_prefix",
    "chunk_fluid_count",
    "modern_chat",
)


@dataclass(frozen=True, slots=True)
class Features:
    """Boolean capabilities for one Minecraft version."""

    version: str = "1.8.9"
    protocol: int = 47
    #: Position is ``x<<38 | z<<12 | y`` (1.14+). Older is ``x<<38 | y<<26 | z`` (1.8-1.13).
    position_packed_xzy: bool = False
    #: Network NBT has no root name (1.20.2+, protocol 764+).
    network_nbt_nameless: bool = False
    #: Slots encode the item id as a VarInt (1.13+); older uses i16 and a damage value.
    slot_item_id_varint: bool = False
    #: Item stacks use structured components (1.20.5+, protocol 766+).
    item_components: bool = False
    #: Blocks have global block-state ids (1.13+); older uses block id + metadata.
    block_state_ids: bool = False
    #: The configuration state exists (1.20.2+).
    configuration_state: bool = False
    #: Chunk batch start/finished packets exist (1.20.2+).
    chunk_batches: bool = False
    #: Paletted containers use the non-spanning packing (1.16+).
    palette_non_spanning: bool = True
    #: The login start packet includes the player UUID (1.20.2+).
    login_start_uuid: bool = False
    #: Built-in compression was introduced in 1.8 (protocol 47).
    compression_supported: bool = True
    #: Server teleports carry an id and the client answers with ``teleport_confirm`` (1.9+).
    teleport_confirm: bool = False
    #: The client sends ``tick_end`` after its movement packet (1.21.2+, protocol 768+).
    tick_end: bool = False
    #: Paletted containers omit their data-array length prefix (1.21.5+, protocol 770+).
    chunk_data_no_length_prefix: bool = False
    #: Chunk sections carry a separate fluid count before the block count (26.1+).
    chunk_fluid_count: bool = False
    #: Chat uses ``chat_message`` / ``chat_command`` and the signed-chat packet family (1.19+).
    modern_chat: bool = False
    #: Default overworld minimum Y and height for this protocol family.
    world_min_y: int = 0
    world_height: int = 256
    #: Physics feature names enabled for this version family (see ``physicsFeatures.json``).
    physics: tuple[str, ...] = ()

    @classmethod
    def for_version(cls, version: str | int) -> Features:
        """Build feature flags for a version string or protocol number."""
        key = version_key(version)
        protocol = _protocol_for(key)
        flags: dict[str, Any] = {name: False for name in _BOOLEAN_FEATURES}
        for name, entry in _protocol_features().items():
            if name in flags:
                flags[name] = protocol >= int(entry["since"])
        values = _protocol_values()
        for name in ("world_min_y", "world_height"):
            value_entry = values.get(name)
            if isinstance(value_entry, dict):
                flags[name] = _transition_value(value_entry, protocol)
        return cls(
            version=key,
            protocol=protocol,
            physics=_physics_features(_physics_key(key)),
            **flags,
        )

    def supports(self, name: str) -> bool:
        """Return whether a capability is enabled; unknown names are ``False``."""
        if name in self.physics:
            return True
        if name in {f.name for f in fields(self)}:
            return bool(getattr(self, name))
        return False

    def as_dict(self) -> dict[str, bool]:
        """Return only the boolean capabilities (useful for logging/tests)."""
        return {
            f.name: bool(getattr(self, f.name))
            for f in fields(self)
            if f.name not in {"version", "protocol", "physics"}
        }


def _transition_value(entry: dict[str, Any], protocol: int) -> int:
    value = int(entry.get("default", 0))
    for transition in entry.get("transitions", []):
        if protocol >= int(transition["since"]):
            value = int(transition["value"])
    return value


def _protocol_for(key: str) -> int:
    from pyflayer.data.versions import protocol_for

    try:
        return protocol_for(key)
    except Exception:
        return 0


def _physics_key(key: str) -> str:
    parts = key.split(".")
    return ".".join(parts[:2])


@lru_cache(maxsize=4)
def _protocol_features_at(data_dir: str) -> dict[str, dict[str, Any]]:
    raw = _read_common(data_dir, "features.json")
    features = raw.get("protocol_features", {})
    return {
        str(name): dict(entry)
        for name, entry in features.items()
        if isinstance(entry, dict) and "since" in entry
    }


@lru_cache(maxsize=4)
def _protocol_values_at(data_dir: str) -> dict[str, dict[str, Any]]:
    raw = _read_common(data_dir, "features.json")
    values = raw.get("protocol_values", {})
    return {str(name): dict(entry) for name, entry in values.items() if isinstance(entry, dict)}


@lru_cache(maxsize=4)
def _physics_features_at(data_dir: str) -> tuple[dict[str, Any], ...]:
    path = Path(data_dir) / "pc" / "common" / "physicsFeatures.json"
    try:
        raw = json.loads(path.read_bytes())
    except (OSError, json.JSONDecodeError) as exc:
        raise DataError("cannot read physicsFeatures.json", path=str(path)) from exc
    if not isinstance(raw, list):
        raise DataError("physicsFeatures.json must contain an array", path=str(path))
    return tuple(entry for entry in raw if isinstance(entry, dict))


def _read_common(data_dir: str, name: str) -> dict[str, Any]:
    path = Path(data_dir) / "pc" / "common" / name
    try:
        raw = json.loads(path.read_bytes())
    except (OSError, json.JSONDecodeError) as exc:
        raise DataError(f"cannot read {name}", path=str(path)) from exc
    if not isinstance(raw, dict):
        raise DataError(f"{name} must contain an object", path=str(path))
    return raw


def _data_dir() -> str:
    return str(default_data_dir())


def _protocol_features() -> dict[str, dict[str, Any]]:
    return _protocol_features_at(_data_dir())


def _protocol_values() -> dict[str, dict[str, Any]]:
    return _protocol_values_at(_data_dir())


def _physics_features(physics_key: str) -> tuple[str, ...]:
    return tuple(
        str(entry["name"])
        for entry in _physics_features_at(_data_dir())
        if physics_key in entry.get("versions", [])
    )
