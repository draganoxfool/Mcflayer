"""1.9-1.12 chunk payload decoding.

The combat family kept the 16-bit global block-state ids but changed each section from a flat
``4096 x uint16`` array to a palette:

* one byte of bits per block (0 for an all-air section);
* a VarInt palette length and VarInt palette entries;
* a VarInt long-array length and packed palette indices;
* 2048 block-light bytes and, in dimensions with sky light, 2048 sky-light bytes.

The decoder returns :class:`~pyflayer.protocol.native.chunk_data.LegacyChunkData` so the existing
column and light application code can be reused without pretending the wire layout is 1.8.
"""

from __future__ import annotations

import math

import numpy as np

from pyflayer.errors import MalformedPacket
from pyflayer.protocol.buffer import PacketReader
from pyflayer.protocol.native.chunk_data import (
    BIOME_BYTES,
    SECTION_BLOCKS,
    SECTION_LIGHT_BYTES,
    LegacyChunkData,
)

__all__ = ["decode_combat_chunk"]


def decode_combat_chunk(
    data: bytes | memoryview,
    bit_map: int,
    *,
    sky_light: bool,
    include_biomes: bool,
) -> LegacyChunkData:
    """Decode one 1.9-1.12 ``map_chunk`` payload."""
    reader = PacketReader(data)
    sections: dict[int, np.ndarray] = {}
    block_light: dict[int, np.ndarray] = {}
    sky_lights: dict[int, np.ndarray] = {}

    for section_index in range(16):
        if not bit_map & (1 << section_index):
            continue
        bits = reader.read_u8()
        if bits == 0:
            states = np.zeros(SECTION_BLOCKS, dtype=np.uint16)
        else:
            states = _read_paletted_section(reader, bits)

        light = np.frombuffer(reader.read_bytes(SECTION_LIGHT_BYTES), dtype=np.uint8).copy()
        light.setflags(write=False)
        block_light[section_index] = light
        if sky_light:
            sky = np.frombuffer(reader.read_bytes(SECTION_LIGHT_BYTES), dtype=np.uint8).copy()
            sky.setflags(write=False)
            sky_lights[section_index] = sky
        sections[section_index] = states

    biomes: np.ndarray | None = None
    if include_biomes:
        biomes = np.frombuffer(reader.read_bytes(BIOME_BYTES), dtype=np.uint8).copy()
        biomes.setflags(write=False)

    return LegacyChunkData(
        sections=sections,
        block_light=block_light,
        sky_light=sky_lights,
        biomes=biomes,
        trailing=reader.read_remaining(),
    )


def _read_paletted_section(reader: PacketReader, bits: int) -> np.ndarray:
    if not 4 <= bits <= 8:
        raise MalformedPacket("1.12 section has invalid bits per block", bits=bits)
    palette_length = reader.read_varint()
    if not 1 <= palette_length <= (1 << bits):
        raise MalformedPacket("1.12 section has invalid palette length", length=palette_length)
    palette = [reader.read_varint() for _ in range(palette_length)]
    if any(value < 0 or value > 0xFFFF for value in palette):
        raise MalformedPacket("1.12 palette contains an invalid block state")

    expected_longs = math.ceil(SECTION_BLOCKS * bits / 64)
    data_length = reader.read_varint()
    if data_length < expected_longs:
        raise MalformedPacket(
            "1.12 section data array is shorter than its palette",
            expected=expected_longs,
            actual=data_length,
        )
    raw = reader.read_bytes(data_length * 8)
    longs = np.frombuffer(raw, dtype="<u8")
    indices = _unpack_spanning(longs[:expected_longs], SECTION_BLOCKS, bits)
    if indices.size and int(indices.max()) >= palette_length:
        raise MalformedPacket("1.12 palette index is out of range")
    table = np.asarray(palette, dtype=np.uint16)
    states: np.ndarray = table[indices].astype(np.uint16, copy=True)
    states.setflags(write=False)
    return states


def _unpack_spanning(longs: np.ndarray, size: int, bits: int) -> np.ndarray:
    """Unpack entries that may cross a 64-bit boundary (the 1.12 layout)."""
    mask = (1 << bits) - 1
    out = np.empty(size, dtype=np.uint16)
    for index in range(size):
        bit_index = index * bits
        long_index, shift = divmod(bit_index, 64)
        value = int(longs[long_index]) >> shift if long_index < len(longs) else 0
        if shift + bits > 64 and long_index + 1 < len(longs):
            value |= int(longs[long_index + 1]) << (64 - shift)
        out[index] = value & mask
    return out
