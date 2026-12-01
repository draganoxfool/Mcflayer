from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from pyflayer.bot import Bot
from pyflayer.data import Features, McData, Version, version_for_protocol, version_key
from pyflayer.data.versions import available_versions, family_for_protocol
from pyflayer.errors import UnsupportedFeatureError, UnsupportedVersion
from pyflayer.models.vec3 import ChunkPos
from pyflayer.protocol.native.chunk_data import decode_legacy_chunk
from pyflayer.testing import FakeServer
from pyflayer.versions import (
    V1_8Adapter,
    VersionAdapter,
    adapter_for,
    resolve_server_status,
    supported_versions,
    tier_for,
)
from pyflayer.world import ChunkColumn


def test_version_registry_names_and_protocols() -> None:
    assert Version.from_name("1.8.9").protocol == 47
    assert Version.from_name("1.8.9").key == "1.8"
    assert Version.from_name("1.8.9").family == "legacy"
    assert Version.from_name("1.20.4").protocol == 765
    assert Version.from_name("1.20.4").family == "configuration"
    assert Version.from_name("26.1").protocol == 775
    assert Version.from_name("26.1").data_version == 4786
    assert Version.from_name("26.1").release_type == "release"


def test_year_based_names_are_not_parsed_as_1x() -> None:
    # 26.1 is a release, not a 1.26.1 pre-release.
    version = Version.from_name("26.1")
    assert version.family == "26"
    assert version.protocol == 775
    assert version.release_type == "release"


def test_protocol_ambiguity_returns_newest_release() -> None:
    # 775 covers 26.1, 26.1.1 and 26.1.2.
    assert Version.from_protocol(775).display_name == "26.1.2"
    assert Version.from_protocol(775).key == "26.1"
    assert Version.from_protocol(47).display_name == "1.8.9"


def test_version_for_protocol_is_a_data_key() -> None:
    assert version_key("1.8.9") == "1.8"
    assert version_key(47) == "1.8"
    assert version_for_protocol(47) == "1.8"
    assert version_key("1.20.4") == "1.20.4"
    with pytest.raises(UnsupportedVersion):
        version_key(999999)


def test_available_versions_are_newest_first() -> None:
    names = available_versions()
    assert names[0].startswith("26.4")
    assert "26.3" in names
    assert "1.8.9" in names
    assert Version.from_name("1.8.9").display_name == "1.8.9"


def test_families_are_based_on_protocol_boundaries() -> None:
    assert family_for_protocol(47) == "legacy"
    assert family_for_protocol(340) == "combat"
    assert family_for_protocol(404) == "flattening"
    assert family_for_protocol(754) == "light"
    assert family_for_protocol(758) == "caves"
    assert family_for_protocol(762) == "wild"
    assert family_for_protocol(763) == "trails"
    assert family_for_protocol(765) == "configuration"
    assert family_for_protocol(766) == "components"
    assert family_for_protocol(770) == "1.21"
    assert family_for_protocol(775) == "26"


def test_features_are_data_driven() -> None:
    legacy = Features.for_version("1.8.9")
    modern = Features.for_version("1.20.4")
    assert legacy.supports("position_packed_xzy") is False
    assert modern.supports("position_packed_xzy") is True
    assert modern.supports("configuration_state") is True
    assert modern.supports("item_components") is False
    assert Features.for_version("1.20.6").supports("item_components") is True
    assert Features.for_version("1.21.5").supports("chunk_data_no_length_prefix") is True
    assert Features.for_version("26.1").supports("chunk_fluid_count") is True
    assert legacy.supports("does_not_exist") is False


def test_physics_features_come_from_the_vendored_table() -> None:
    assert Features.for_version("1.8.9").supports("independentLiquidGravity") is True
    assert Features.for_version("1.8.9").supports("climbUsingJump") is False
    assert Features.for_version("1.20.4").supports("climbUsingJump") is True
    assert Features.for_version("26.1").supports("proportionalLiquidGravity") is True


def test_tiers_are_explicit_and_unknown_versions_unsupported() -> None:
    assert tier_for("1.8.9") == 1
    assert tier_for("1.20.4") == 3
    assert tier_for("26.1") == 3
    assert tier_for("1.99.9") is None
    assert supported_versions() == ("1.8.9",)
    assert supported_versions(3) == ("1.8.9", "1.20.4", "26.1")


def test_v1_8_chunk_adapter_matches_the_native_reader() -> None:
    mc = McData.load("1.8.9")
    adapter = adapter_for(mc)
    assert isinstance(adapter, V1_8Adapter)
    payload = bytes(4096 * 2 + 2048 + 2048 + 256)
    fields = {"x": 3, "z": -2, "groundUp": True, "bitMap": 1, "chunkData": payload}
    column = adapter.decode_chunk(fields, dimension=0)
    native = decode_legacy_chunk(payload, 1, sky_light=True, include_biomes=True)
    expected = ChunkColumn.from_legacy(ChunkPos(3, -2), native)
    assert column.pos == expected.pos
    assert column.section_count == expected.section_count == 1
    assert column.biomes is not None and expected.biomes is not None
    assert (column.biomes == expected.biomes).all()
    assert column.sections[0] is not None and expected.sections[0] is not None
    assert (column.sections[0].states() == expected.sections[0].states()).all()


def test_v1_8_spawn_normalization_matches_the_old_helpers() -> None:
    adapter = adapter_for(McData.load("1.8.9"))
    position = adapter.fixed_position({"x": 32, "y": 64 * 32, "z": -16})
    assert (position.x, position.y, position.z) == (1.0, 64.0, -0.5)
    assert adapter.rotation(64) == 90.0
    velocity = adapter.velocity({"x": 8000, "y": -4000, "z": 0})
    assert (velocity.x, velocity.y, velocity.z) == (1.0, -0.5, 0.0)
    assert adapter.metadata({"0": 1, "2": "x"}) == {0: 1, 2: "x"}
    assert adapter.metadata(None) == {}


def test_missing_family_adapter_fails_loudly() -> None:
    with pytest.raises(UnsupportedFeatureError) as info:
        adapter_for(McData.load("1.20.4"))
    assert info.value.feature == "configuration play adapter"
    assert info.value.version == "1.20.4"
    assert info.value.tier == 3

    with pytest.raises(UnsupportedFeatureError) as base:
        VersionAdapter(McData.load("1.20.4")).decode_chunk({})
    assert base.value.feature == "chunk decoding"
    assert base.value.version == "1.20.4"


def test_resolve_server_status_supported_and_unsupported() -> None:
    supported = resolve_server_status(SimpleNamespace(protocol=47, version_name="1.8.9"))
    assert supported.display_name == "1.8.9"

    with pytest.raises(UnsupportedVersion) as unknown:
        resolve_server_status(SimpleNamespace(protocol=999999, version_name="future"))
    assert unknown.value.fields["supported"] == ("1.8.9",)

    with pytest.raises(UnsupportedVersion) as no_adapter:
        resolve_server_status(SimpleNamespace(protocol=765, version_name="1.20.4"))
    assert no_adapter.value.fields["reported_protocol"] == 765
    assert no_adapter.value.fields["supported"] == ("1.8.9",)


def test_bot_exposes_features_and_tier_metadata() -> None:
    bot = Bot("Steve")
    assert bot.version == "1.8.9"
    assert bot.supports("teleport_confirm") is False
    assert bot.supports("independentLiquidGravity") is True
    assert bot.version_info.protocol == 47
    assert bot.adapter.family == "legacy"

    by_protocol = Bot("Steve", version=47)
    assert by_protocol.version == "1.8.9"
    assert by_protocol.version_info.protocol == 47


async def test_bot_auto_detects_version_from_status_ping() -> None:
    async with FakeServer() as server:
        bot = Bot("Steve", host="127.0.0.1", port=server.port, version="auto", use_srv=False)
        assert bot.version == "auto"
        await bot.connect()
        assert bot.version == "1.8.9"
        assert bot.version_info.protocol == 47
        await bot.close()


async def test_bot_auto_rejects_unsupported_server_version() -> None:
    async with FakeServer(status_version="1.20.4", status_protocol=765) as server:
        bot = Bot("Steve", host="127.0.0.1", port=server.port, version="auto", use_srv=False)
        with pytest.raises(UnsupportedVersion) as info:
            await bot.connect()
        assert info.value.fields["reported_version"] == "1.20.4"
        assert info.value.fields["supported"] == ("1.8.9",)
        assert not bot.connected


async def test_existing_default_version_still_bypasses_detection() -> None:
    async with FakeServer() as server:
        bot = Bot("Steve", host="127.0.0.1", port=server.port, use_srv=False)
        await bot.connect()
        assert bot.version == "1.8.9"
        task = asyncio.create_task(bot.run())
        await asyncio.sleep(0.02)
        await bot.close()
        await asyncio.gather(task, return_exceptions=True)
