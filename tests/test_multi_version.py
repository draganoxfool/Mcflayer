"""Cross-version adapter and chunk tests for the 2.0 support matrix."""

from __future__ import annotations

import asyncio
import uuid

import pytest

from pyflayer.bot import Bot
from pyflayer.data import McData
from pyflayer.models.enums import ConnectionState
from pyflayer.models.vec3 import BlockPos, ChunkPos
from pyflayer.protocol.auth.offline import offline_uuid
from pyflayer.protocol.client import ProtocolClient
from pyflayer.protocol.connection import Connection
from pyflayer.protocol.protodef import Packet
from pyflayer.protocol.registry import PacketRegistry
from pyflayer.protocol.varint import encode_varint
from pyflayer.versions import V1_12Adapter, V1_20_4Adapter, V26_1Adapter, adapter_for
from pyflayer.world import ChunkColumn


def test_family_adapters_are_selected() -> None:
    assert isinstance(adapter_for(McData.load("1.12.2")), V1_12Adapter)
    assert isinstance(adapter_for(McData.load("1.20.4")), V1_20_4Adapter)
    assert isinstance(adapter_for(McData.load("26.1")), V26_1Adapter)


@pytest.mark.parametrize("version", ["1.20.4", "26.1"])
def test_empty_modern_chunk_has_full_world_height(version: str) -> None:
    mc = McData.load(version)
    adapter = adapter_for(mc)
    section = (
        b"\x00\x00"
        + (b"\x00\x00" if mc.features.chunk_fluid_count else b"")
        + b"\x00\x00"  # block container: single air
        + b"\x00\x00"  # biome container: single biome
    )
    payload = section * (mc.features.world_height // 16)
    column = adapter.decode_chunk({"x": 2, "z": -3, "chunkData": payload})
    assert isinstance(column, ChunkColumn)
    assert column.pos == ChunkPos(2, -3)
    assert len(column.sections) == mc.features.world_height // 16
    assert column.min_y == -64
    assert column.non_air == 0
    assert column.block_state_id(0, column.min_y, 0) == 0


def _pack_combat(states: list[int], bits: int) -> bytes:
    words = [0] * ((4096 * bits + 63) // 64)
    mask = (1 << bits) - 1
    for index, value in enumerate(states):
        bit_index = index * bits
        word, shift = divmod(bit_index, 64)
        words[word] |= (value & mask) << shift
        if shift + bits > 64:
            words[word + 1] |= (value & mask) >> (64 - shift)
    return b"".join(word.to_bytes(8, "little") for word in words)


def _combat_section(palette: tuple[int, ...], bits: int, states: list[int]) -> bytes:
    packed = _pack_combat(states, bits)
    return (
        bytes((bits,))
        + encode_varint(len(palette))
        + b"".join(encode_varint(value) for value in palette)
        + encode_varint(len(packed) // 8)
        + packed
        + bytes(2048)
        + bytes(2048)
    )


def test_1_12_chunk_decodes_paletted_sections() -> None:
    mc = McData.load("1.12.2")
    adapter = adapter_for(mc)
    states = [0] * 4096
    states[0] = 1
    payload = _combat_section((0, 16), 4, states) + bytes(256)
    column = adapter.decode_chunk(
        {"x": 0, "z": 0, "groundUp": True, "bitMap": 1, "chunkData": payload}
    )
    assert column.section_count == 1
    assert column.non_air == 1
    assert column.block_state_id(0, 0, 0) == 16
    assert column.block_state_id(1, 0, 0) == 0


@pytest.mark.parametrize("version", ["1.12.2", "1.20.4", "26.1"])
def test_login_and_settings_encode(version: str) -> None:
    mc = McData.load(version)
    adapter = adapter_for(mc)
    registry = PacketRegistry(mc)
    login_fields = adapter.login_start_fields(
        "Steve", "5627dd98-e6be-3c21-b8a8-e92344183641"
    )
    payload = registry.encode("login", "toServer", "login_start", login_fields)
    decoded = registry.decode("login", "toServer", payload)
    assert decoded.name == "login_start"
    if version != "1.12.2":
        assert "layout" not in decoded.fields
    settings_state = "configuration" if mc.features.configuration_state else "play"
    if "settings" in registry.packet_names(settings_state, "toServer"):
        encoded = registry.encode(settings_state, "toServer", "settings", adapter.settings_fields())
        assert registry.decode(settings_state, "toServer", encoded).name == "settings"


def test_global_block_state_mapping() -> None:
    mc = McData.load("1.20.4")
    adapter = adapter_for(mc)
    block = mc.blocks["stone"]
    state = adapter.block_state(block.default_state_id)
    assert state.name == "stone"
    assert state.block_id == block.id


def test_26_1_join_reads_world_state() -> None:
    bot = Bot("Steve", version="26.1")
    packet = Packet(
        name="login",
        fields={
            "entityId": 12,
            "worldState": {
                "dimension": 1,
                "name": "minecraft:overworld",
                "gamemode": "adventure",
            },
        },
        state="play",
        direction="toClient",
        raw_len=0,
    )
    asyncio.run(bot._on_join(packet))
    assert bot.dimension == 1
    assert bot.game_mode == 2
    assert bot._join_event is not None
    assert bot._join_event.dimension == 1


def test_modern_chunk_world_coordinates() -> None:
    mc = McData.load("1.20.4")
    adapter = adapter_for(mc)
    payload = b"\x00\x00\x00\x00\x00\x00" * (mc.features.world_height // 16)
    column = adapter.decode_chunk({"x": 1, "z": 1, "chunkData": payload})
    assert column.block_state_id(0, -64, 0) == 0
    assert column.block_state_id(0, 319, 0) == 0
    assert BlockPos(16, -64, 16).chunk == column.pos


@pytest.mark.parametrize("version", ["1.12.2", "1.20.4", "26.1"])
async def test_client_completes_login_and_configuration(version: str) -> None:
    """Exercise the real ProtocolClient state machine against a scripted server."""
    mc = McData.load(version)
    registry = PacketRegistry(mc)
    finished = asyncio.Event()

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        conn = Connection(reader, writer)
        try:
            await conn.read_payload()  # handshake
            login = registry.decode(
                "login", "toServer", await conn.read_payload()
            )
            username = str(login.fields.get("username", "Steve"))
            player_uuid: object = offline_uuid(username)
            if mc.features.login_start_uuid:
                player_uuid = uuid.UUID(str(player_uuid))
            await conn.write_payload(
                registry.encode(
                    "login",
                    "toClient",
                    "success",
                    {
                        "uuid": player_uuid,
                        "username": username,
                        "properties": [],
                    },
                )
            )
            if "login_acknowledged" in registry.packet_names("login", "toServer"):
                ack = registry.decode(
                    "login", "toServer", await conn.read_payload()
                )
                assert ack.name == "login_acknowledged"
            if mc.features.configuration_state:
                settings = registry.decode(
                    "configuration", "toServer", await conn.read_payload()
                )
                assert settings.name == "settings"
                await conn.write_payload(
                    registry.encode(
                        "configuration", "toClient", "finish_configuration", {}
                    )
                )
                finish = registry.decode(
                    "configuration", "toServer", await conn.read_payload()
                )
                assert finish.name == "finish_configuration"
            finished.set()
            await conn.read_payload()
        finally:
            await conn.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    client = ProtocolClient(
        "127.0.0.1", "Steve", port=port, version=version, use_srv=False
    )
    try:
        session = await client.connect()
        assert session.username == "Steve"
        assert client.state.state is ConnectionState.PLAY
        await asyncio.wait_for(finished.wait(), timeout=2.0)
    finally:
        await client.close()
        server.close()
        await server.wait_closed()
