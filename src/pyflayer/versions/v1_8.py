"""1.8.x family adapter (reference baseline, protocol 47).

Everything here already worked in the 1.8-only implementation; it lives in an adapter so the Bot
core is version-neutral. The wire layout itself still comes from the protocol schema and the
low-level native chunk reader.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pyflayer.models.vec3 import ChunkPos, Vec3
from pyflayer.physics.collision import STEP_HEIGHT
from pyflayer.physics.engine import (
    AIR_ACCELERATION,
    GRAVITY,
    JUMP_VELOCITY,
    PLAYER_SPEED,
    SNEAK_MULTIPLIER,
    SPRINT_MULTIPLIER,
)
from pyflayer.physics.state import PLAYER_EYE_HEIGHT, PLAYER_HEIGHT, PLAYER_WIDTH
from pyflayer.protocol.native.chunk_data import decode_legacy_chunk
from pyflayer.versions.base import BlockChange, PhysicsProfile, VersionAdapter
from pyflayer.world.block import BlockState
from pyflayer.world.chunk import ChunkColumn

__all__ = ["V1_8Adapter"]


class V1_8Adapter(VersionAdapter):
    """Adapter for the 1.8 protocol family."""

    family = "legacy"

    # ------------------------------------------------------------------ chunks
    def decode_chunk(
        self,
        fields: Mapping[str, Any],
        *,
        dimension: int | str | None = None,
        existing: ChunkColumn | None = None,
    ) -> ChunkColumn:
        pos = ChunkPos(int(fields.get("x", 0)), int(fields.get("z", 0)))
        ground_up = bool(fields.get("groundUp", True))
        data = decode_legacy_chunk(
            bytes(fields.get("chunkData", b"")),
            int(fields.get("bitMap", 0)),
            # 1.8 sends sky light whenever the dimension has a sky, not only on ground-up chunks.
            sky_light=(dimension or 0) == 0,
            include_biomes=ground_up,
        )
        if ground_up or existing is None:
            return ChunkColumn.from_legacy(pos, data)
        return existing.with_legacy_update(data)

    def decode_bulk_chunks(
        self, fields: Mapping[str, Any], *, dimension: int | str | None = None
    ) -> list[ChunkColumn]:
        del dimension
        sky_light = bool(fields.get("skyLightSent", True))
        raw = memoryview(bytes(fields.get("data", b"")))
        entries = fields.get("meta", [])
        if not isinstance(entries, list):
            return []
        columns: list[ChunkColumn] = []
        offset = 0
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            bit_map = int(entry.get("bitMap", 0))
            size = bit_map.bit_count() * (4096 * 2 + 2048 + (2048 if sky_light else 0)) + 256
            data = decode_legacy_chunk(
                raw[offset : offset + size],
                bit_map,
                sky_light=sky_light,
                include_biomes=True,
            )
            offset += size
            pos = ChunkPos(int(entry.get("x", 0)), int(entry.get("z", 0)))
            columns.append(ChunkColumn.from_legacy(pos, data))
        return columns

    # ------------------------------------------------------------------ blocks
    def block_state_id(self, fields: Mapping[str, Any]) -> int | None:
        value = fields.get("type")
        if value is None:
            return None
        return int(value)

    def block_state(self, state_id: int) -> BlockState:
        return BlockState.from_legacy(state_id, self.mc)

    def multi_block_changes(self, fields: Mapping[str, Any]) -> list[BlockChange]:
        chunk = ChunkPos(int(fields.get("chunkX", 0)), int(fields.get("chunkZ", 0)))
        records = fields.get("records", [])
        if not isinstance(records, list):
            return []
        changes: list[BlockChange] = []
        for record in records:
            if not isinstance(record, dict):
                continue
            horizontal = int(record.get("horizontalPos", 0))
            changes.append(
                BlockChange(
                    chunk=chunk,
                    x=horizontal >> 4,
                    y=int(record.get("y", 0)),
                    z=horizontal & 15,
                    state_id=int(record.get("blockId", 0)),
                )
            )
        return changes

    # ------------------------------------------------------------------ entities
    def fixed_position(self, fields: Mapping[str, Any]) -> Vec3:
        """1.8 fixed-point entity position (1/32 block)."""
        return Vec3(
            int(fields.get("x", 0)) / 32.0,
            int(fields.get("y", 0)) / 32.0,
            int(fields.get("z", 0)) / 32.0,
        )

    def rotation(self, value: object) -> float:
        """1.8 rotation byte (1/256 turn) to degrees."""
        return _as_int(value) * 360.0 / 256.0

    def velocity(self, value: object) -> Vec3:
        """1.8 velocity (1/8000 block per tick) to blocks per tick."""
        if not isinstance(value, dict):
            return Vec3(0.0, 0.0, 0.0)
        return Vec3(
            int(value.get("x", 0)) / 8000.0,
            int(value.get("y", 0)) / 8000.0,
            int(value.get("z", 0)) / 8000.0,
        )

    def metadata(self, value: object) -> dict[int, Any]:
        if not isinstance(value, dict):
            return {}
        return {_as_int(key): item for key, item in value.items()}

    # ------------------------------------------------------------------ chat/login
    def chat_fields(self, message: str) -> dict[str, object]:
        return {"message": message}

    def login_start_fields(self, username: str, uuid: str | None = None) -> dict[str, object]:
        del uuid  # 1.8 does not carry a UUID in Login Start.
        return {"username": username}

    def settings_fields(self) -> dict[str, object]:
        return {
            "locale": "en_US",
            "viewDistance": 2,
            "chatFlags": 0,
            "chatColors": True,
            "skinParts": 0x7F,
        }

    def client_command_fields(self, action: str) -> dict[str, object]:
        return {"payload": action}

    # ------------------------------------------------------------------ physics
    def physics_profile(self) -> PhysicsProfile:
        return PhysicsProfile(
            player_width=PLAYER_WIDTH,
            player_height=PLAYER_HEIGHT,
            eye_height=PLAYER_EYE_HEIGHT,
            step_height=STEP_HEIGHT,
            gravity=GRAVITY,
            jump_velocity=JUMP_VELOCITY,
            player_speed=PLAYER_SPEED,
            air_acceleration=AIR_ACCELERATION,
            sprint_multiplier=SPRINT_MULTIPLIER,
            sneak_multiplier=SNEAK_MULTIPLIER,
            feature_names=self.features.physics,
        )


def _as_int(value: object) -> int:
    """Coerce a decoded wire value to an int, treating junk as zero."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float, str, bytes, bytearray)):
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0
    return 0
