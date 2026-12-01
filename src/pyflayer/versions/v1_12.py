"""1.12.x (combat family) adapter.

1.9-1.12 keep the 16-bit block-state ids, but chunk sections use a bits-per-block palette,
packed longs and light arrays. The chunk packet carries a VarInt bit mask, a byte buffer and
block-entity NBT records. Entity positions are doubles and relative moves are fixed-point
multiples of 1/4096, unlike 1.8.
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
from pyflayer.versions.base import BlockChange, PhysicsProfile, VersionAdapter
from pyflayer.versions.v1_12_chunk import decode_combat_chunk
from pyflayer.world.block import BlockState
from pyflayer.world.chunk import ChunkColumn

__all__ = ["V1_12Adapter"]


class V1_12Adapter(VersionAdapter):
    """Adapter for the 1.9-1.12 combat family."""

    family = "combat"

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
        data = decode_combat_chunk(
            bytes(fields.get("chunkData", b"")),
            int(fields.get("bitMap", 0)),
            sky_light=(dimension in (None, 0, "minecraft:overworld")),
            include_biomes=ground_up,
        )
        column = (
            ChunkColumn.from_legacy(pos, data)
            if ground_up or existing is None
            else existing.with_legacy_update(data)
        )
        for record in fields.get("blockEntities", []) or []:
            if not isinstance(record, dict):
                continue
            local = (
                int(record.get("x", 0)),
                int(record.get("y", 0)),
                int(record.get("z", 0)),
            )
            from pyflayer.models.vec3 import BlockPos

            column.block_entities[
                BlockPos(pos.x * 16 + local[0], local[1], pos.z * 16 + local[2])
            ] = record
        return column

    def block_state_id(self, fields: Mapping[str, Any]) -> int | None:
        value = fields.get("type", fields.get("blockId"))
        return None if value is None else int(value)

    def block_state(self, state_id: int) -> BlockState:
        return BlockState.from_legacy(state_id, self.mc)

    def multi_block_changes(self, fields: Mapping[str, Any]) -> list[BlockChange]:
        chunk = ChunkPos(int(fields.get("chunkX", 0)), int(fields.get("chunkZ", 0)))
        changes: list[BlockChange] = []
        for record in fields.get("records", []) or []:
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
        return Vec3(
            float(fields.get("x", 0.0)),
            float(fields.get("y", 0.0)),
            float(fields.get("z", 0.0)),
        )

    def rotation(self, value: object) -> float:
        return _as_int(value) * 360.0 / 256.0

    def velocity(self, value: object) -> Vec3:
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
        del uuid
        return {"username": username}

    def settings_fields(self) -> dict[str, object]:
        return {
            "locale": "en_US",
            "viewDistance": 2,
            "chatFlags": 0,
            "chatColors": True,
            "skinParts": 0x7F,
            "mainHand": 1,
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
            liquid_gravity=0.02,
            feature_names=self.features.physics,
        )


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float, str, bytes, bytearray)):
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0
    return 0
