"""Version-family adapter interface.

The Bot core talks to this interface, never to a protocol number. An adapter owns every rule the
``protocol.json`` schema cannot express for its family:

* chunk payload decoding and the block-state mapping;
* entity spawn position/rotation/velocity and metadata shape;
* chat and login field construction;
* the physics constant profile.

Methods that a family has not implemented raise :class:`~pyflayer.errors.UnsupportedFeatureError`
naming the feature and version. A missing adapter must never silently no-op.

Examples:
    >>> from pyflayer.data import McData
    >>> adapter = VersionAdapter(McData.load("1.8.9"))
    >>> adapter.version.display_name
    '1.8.9'
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, NoReturn

from pyflayer.data.loader import McData
from pyflayer.data.versions import Version
from pyflayer.errors import UnsupportedFeatureError
from pyflayer.models.vec3 import BlockPos, ChunkPos, Vec3

if TYPE_CHECKING:
    from pyflayer.world.block import BlockState
    from pyflayer.world.chunk import ChunkColumn

__all__ = ["BlockChange", "PhysicsProfile", "VersionAdapter"]


@dataclass(frozen=True, slots=True)
class BlockChange:
    """One block change decoded by a family adapter."""

    chunk: ChunkPos
    x: int
    y: int
    z: int
    state_id: int

    @property
    def position(self) -> BlockPos:
        """Absolute block position."""
        return BlockPos(self.chunk.x * 16 + self.x, self.y, self.chunk.z * 16 + self.z)


@dataclass(frozen=True, slots=True)
class PhysicsProfile:
    """Physics constants for one family.

    The values are the same constants the 1.8 engine already uses; later families will override
    them (liquid gravity, ladder jumping, pose heights). Keeping them in one object makes the
    per-version table explicit instead of spreading literals through the engine.
    """

    player_width: float = 0.6
    player_height: float = 1.8
    eye_height: float = 1.62
    step_height: float = 0.6
    gravity: float = 0.08
    jump_velocity: float = 0.42
    player_speed: float = 0.1
    air_acceleration: float = 0.02
    sprint_multiplier: float = 1.3
    sneak_multiplier: float = 0.3
    liquid_gravity: float = 0.02
    ladder_jump: bool = False
    feature_names: tuple[str, ...] = field(default_factory=tuple)


class VersionAdapter:
    """Default (unsupported) implementation of the family adapter.

    Subclasses implement the operations they can support. The base class deliberately raises for
    every operation so a missing override is loud.
    """

    family: str = "unknown"

    def __init__(self, mc: McData) -> None:
        self.mc = mc
        self.version: Version = mc.version
        self.features = mc.features

    # ------------------------------------------------------------------ features
    def supports(self, feature: str) -> bool:
        """Whether this version supports a named feature."""
        return self.features.supports(feature)

    # ------------------------------------------------------------------ chunks
    def decode_chunk(
        self,
        fields: Mapping[str, Any],
        *,
        dimension: int | str | None = None,
        existing: ChunkColumn | None = None,
    ) -> ChunkColumn:
        """Decode one chunk packet into a column."""
        self._unsupported("chunk decoding")

    def decode_bulk_chunks(
        self, fields: Mapping[str, Any], *, dimension: int | str | None = None
    ) -> list[ChunkColumn]:
        """Decode a bulk chunk packet into columns."""
        self._unsupported("bulk chunk decoding")

    def block_state_id(self, fields: Mapping[str, Any]) -> int | None:
        """State id carried by a block-change packet, or ``None`` when the packet is malformed."""
        self._unsupported("block state mapping")

    def block_state(self, state_id: int) -> BlockState:
        """Resolve a wire state id to the internal model."""
        self._unsupported("block state mapping")

    def multi_block_changes(self, fields: Mapping[str, Any]) -> list[BlockChange]:
        """Decode a multi-block-change payload into internal changes."""
        self._unsupported("multi block change")

    # ------------------------------------------------------------------ entities
    def fixed_position(self, fields: Mapping[str, Any]) -> Vec3:
        """Decode a spawn/teleport position from a packet."""
        self._unsupported("entity position format")

    def rotation(self, value: object) -> float:
        """Decode a wire rotation to degrees."""
        self._unsupported("entity rotation format")

    def velocity(self, value: object) -> Vec3:
        """Decode a wire velocity to blocks per tick."""
        self._unsupported("entity velocity format")

    def metadata(self, value: object) -> dict[int, Any]:
        """Decode an entity metadata payload into keyed values."""
        self._unsupported("entity metadata format")

    # ------------------------------------------------------------------ chat/login
    def chat_fields(self, message: str) -> dict[str, object]:
        """Serverbound chat fields for a message."""
        self._unsupported("chat sending")

    def login_start_fields(self, username: str, uuid: str | None = None) -> dict[str, object]:
        """Serverbound login-start fields."""
        self._unsupported("login start")

    def settings_fields(self) -> dict[str, object]:
        """Serverbound client-settings fields (configuration or play)."""
        self._unsupported("client settings")

    def client_command_fields(self, action: str) -> dict[str, object]:
        """Serverbound client-command fields for an action name (``perform_respawn``)."""
        self._unsupported("client command")

    # ------------------------------------------------------------------ physics
    def physics_profile(self) -> PhysicsProfile:
        """Physics constants for this family."""
        self._unsupported("physics profile")

    # ------------------------------------------------------------------ internals
    def _unsupported(self, feature: str) -> NoReturn:
        from pyflayer.versions.tiers import tier_for

        raise UnsupportedFeatureError(
            feature,
            self.version.display_name,
            tier=tier_for(self.version),
            family=self.family,
        )
