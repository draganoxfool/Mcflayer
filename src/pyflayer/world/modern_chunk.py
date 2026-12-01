"""Modern (1.18+) chunk payload decoding.

A modern chunk packet carries an opaque ``chunkData`` buffer. The buffer is a sequence of
16x16x16 sections; each section is a non-air block count, optionally a fluid count (26.1+),
a paletted block-state container and a paletted biome container. Sections are always present,
including empty ones, so the number of sections is determined by the world height rather than a
bit mask.

The decoder deliberately does not interpret heightmaps or lighting. Blocks are the part the Bot
API needs, and the light arrays remain the server's responsibility for rendering.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from pyflayer.data.features import Features
from pyflayer.errors import MalformedPacket
from pyflayer.protocol.buffer import PacketReader
from pyflayer.world.palette import PalettedContainer

__all__ = ["ModernChunkData", "decode_modern_chunk"]

SECTION_BLOCKS = 4096
SECTION_BIOMES = 64


@dataclass(frozen=True, slots=True)
class ModernChunkSection:
    """One decoded modern section."""

    blocks: PalettedContainer
    block_count: int
    biomes: PalettedContainer
    block_light: np.ndarray | None = None
    sky_light: np.ndarray | None = None


@dataclass(frozen=True, slots=True)
class ModernChunkData:
    """Decoded sections of one modern chunk column."""

    sections: dict[int, ModernChunkSection] = field(default_factory=dict)
    biomes: tuple[PalettedContainer, ...] = ()
    trailing: bytes = b""


def decode_modern_chunk(
    data: bytes | memoryview,
    *,
    min_y: int,
    height: int,
    features: Features,
    sky_light: list[bytes] | None = None,
    block_light: list[bytes] | None = None,
    sky_light_mask: int = 0,
    block_light_mask: int = 0,
) -> ModernChunkData:
    """Decode a modern ``chunkData`` payload.

    Args:
        data: The bytes after the packet's VarInt length prefix.
        min_y: Minimum world Y for this dimension.
        height: World height in blocks (384 for 1.18+ overworld).
        features: Version flags controlling the fluid count and container length prefix.
        sky_light: Light arrays in section order, if supplied.
        block_light: Block-light arrays in section order, if supplied.
        sky_light_mask: Bit set of sections with sky light.
        block_light_mask: Bit set of sections with block light.

    Raises:
        MalformedPacket: When the section stream is truncated or leaves unexpected bytes.
    """
    reader = PacketReader(data, features=features)
    section_count = max(1, height // 16)
    sections: dict[int, ModernChunkSection] = {}
    sky_index = 0
    block_index = 0

    for section_index in range(section_count):
        block_count = reader.read_i16()
        if features.chunk_fluid_count:
            reader.read_i16()  # fluid count; it is not part of the Bot model
        blocks = PalettedContainer.decode(
            reader,
            size=SECTION_BLOCKS,
            min_bits=4,
            no_length_prefix=features.chunk_data_no_length_prefix,
        )
        biomes = PalettedContainer.decode(
            reader,
            size=SECTION_BIOMES,
            min_bits=1,
            no_length_prefix=features.chunk_data_no_length_prefix,
        )
        sky = None
        block = None
        if (
            sky_light is not None
            and sky_light_mask & (1 << section_index)
            and sky_index < len(sky_light)
        ):
            sky = _light_array(sky_light[sky_index])
            sky_index += 1
        if (
            block_light is not None
            and block_light_mask & (1 << section_index)
            and block_index < len(block_light)
        ):
            block = _light_array(block_light[block_index])
            block_index += 1
        sections[section_index] = ModernChunkSection(
            blocks=blocks,
            block_count=block_count,
            biomes=biomes,
            block_light=block,
            sky_light=sky,
        )

    trailing = reader.read_remaining()
    if trailing:
        raise MalformedPacket(
            "modern chunk payload has trailing bytes",
            remaining=len(trailing),
            sections=section_count,
        )
    return ModernChunkData(
        sections=sections,
        biomes=tuple(section.biomes for section in sections.values()),
    )


def _light_array(values: bytes) -> np.ndarray:
    array = np.frombuffer(values, dtype=np.uint8).copy()
    array.setflags(write=False)
    return array
