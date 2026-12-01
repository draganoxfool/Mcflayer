"""Modern (1.18-26.x) family adapters.

The modern protocol families share the same Bot-facing rules: global block-state ids, paletted
chunk sections, double entity positions and the configuration state. The differences that matter
to the decoder are represented by :class:`~pyflayer.data.features.Features`: 26.1 adds a fluid
count to every section and 1.21.5+ removes the paletted data length prefix.
"""

from __future__ import annotations

import time
import uuid as _uuid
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
from pyflayer.world.block import BlockState
from pyflayer.world.chunk import ChunkColumn
from pyflayer.world.modern_chunk import decode_modern_chunk
from pyflayer.world.section import ChunkSection

__all__ = ["ModernAdapter", "V1_20_4Adapter", "V26_1Adapter"]


class ModernAdapter(VersionAdapter):
    """Shared implementation for 1.18+ families."""

    family = "configuration"

    # ------------------------------------------------------------------ chunks
    def decode_chunk(
        self,
        fields: Mapping[str, Any],
        *,
        dimension: int | str | None = None,
        existing: ChunkColumn | None = None,
    ) -> ChunkColumn:
        del dimension, existing
        pos = ChunkPos(int(fields.get("x", 0)), int(fields.get("z", 0)))
        sky_mask = _mask(fields.get("skyLightMask"))
        block_mask = _mask(fields.get("blockLightMask"))
        data = decode_modern_chunk(
            bytes(fields.get("chunkData", b"")),
            min_y=self.features.world_min_y,
            height=self.features.world_height,
            features=self.features,
            sky_light=_light_arrays(fields.get("skyLight")),
            block_light=_light_arrays(fields.get("blockLight")),
            sky_light_mask=sky_mask,
            block_light_mask=block_mask,
        )
        sections: list[ChunkSection | None] = [None] * (self.features.world_height // 16)
        for index, section in data.sections.items():
            if 0 <= index < len(sections):
                sections[index] = ChunkSection(
                    section.blocks,
                    non_air=max(0, section.block_count),
                    block_light=section.block_light,
                    sky_light=section.sky_light,
                )
        return ChunkColumn(
            pos,
            min_y=self.features.world_min_y,
            height=self.features.world_height,
            sections=sections,
        )

    def block_state_id(self, fields: Mapping[str, Any]) -> int | None:
        value = fields.get("type", fields.get("blockId"))
        return None if value is None else int(value)

    def block_state(self, state_id: int) -> BlockState:
        return BlockState.from_global(state_id, self.mc)

    def multi_block_changes(self, fields: Mapping[str, Any]) -> list[BlockChange]:
        coordinates = fields.get("chunkCoordinates")
        if not isinstance(coordinates, dict):
            return []
        chunk = ChunkPos(int(coordinates.get("x", 0)), int(coordinates.get("z", 0)))
        section_y = int(coordinates.get("y", 0))
        records = fields.get("records", [])
        changes: list[BlockChange] = []
        if not isinstance(records, list):
            return changes
        for index, raw in enumerate(records):
            local_x = index & 15
            local_z = (index >> 4) & 15
            local_y = (index >> 8) & 15
            changes.append(
                BlockChange(
                    chunk=chunk,
                    x=local_x,
                    y=(section_y << 4) + local_y,
                    z=local_z,
                    state_id=int(raw),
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
        values = [value.get("x", 0), value.get("y", 0), value.get("z", 0)]
        if all(isinstance(item, float) for item in values):
            return Vec3(float(values[0]), float(values[1]), float(values[2]))
        return Vec3(
            int(values[0]) / 8000.0,
            int(values[1]) / 8000.0,
            int(values[2]) / 8000.0,
        )

    def metadata(self, value: object) -> dict[int, Any]:
        if not isinstance(value, dict):
            return {}
        return {_as_int(key): item for key, item in value.items()}

    # ------------------------------------------------------------------ chat/login
    def chat_fields(self, message: str) -> dict[str, object]:
        fields: dict[str, object] = {
            "message": message,
            "timestamp": int(time.time() * 1000),
            "salt": 0,
            "signature": None,
            "offset": 0,
            "acknowledged": b"\x00\x00\x00",
        }
        if self.features.protocol >= 775:
            fields["checksum"] = 0
        return fields

    def login_start_fields(self, username: str, uuid: str | None = None) -> dict[str, object]:
        if uuid is None:
            raise ValueError("modern login requires a player UUID")
        return {"username": username, "playerUUID": _uuid.UUID(str(uuid))}

    def settings_fields(self) -> dict[str, object]:
        fields: dict[str, object] = {
            "locale": "en_US",
            "viewDistance": 2,
            "chatFlags": 0,
            "chatColors": True,
            "skinParts": 0x7F,
        }
        fields.update(
            {
                "mainHand": 1,
                "enableTextFiltering": False,
                "enableServerListing": True,
            }
        )
        if self.features.protocol >= 775:
            fields["particleStatus"] = "all"
        return fields

    def client_command_fields(self, action: str) -> dict[str, object]:
        return {"actionId": action}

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
            ladder_jump="climbUsingJump" in self.features.physics,
            feature_names=self.features.physics,
        )


class V1_20_4Adapter(ModernAdapter):
    """Configuration-family adapter for 1.20.2-1.20.4."""

    family = "configuration"


class V26_1Adapter(ModernAdapter):
    """26.x family adapter (fluid-count chunk sections)."""

    family = "26"


def _mask(value: object) -> int:
    if not isinstance(value, list):
        return 0
    result = 0
    for index, word in enumerate(value):
        result |= (int(word) & 0xFFFFFFFFFFFFFFFF) << (64 * index)
    return result


def _light_arrays(value: object) -> list[bytes] | None:
    if not isinstance(value, list):
        return None
    return [bytes(item) for item in value if isinstance(item, (bytes, bytearray, memoryview))]


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float, str, bytes, bytearray)):
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0
    return 0
