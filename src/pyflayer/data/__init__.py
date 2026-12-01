"""Data-driven Minecraft registries and feature flags (``minecraft-data``)."""

from __future__ import annotations

from pyflayer.data.features import Features
from pyflayer.data.fetch import DataFetcher, DataLock, LockedFile, LockedVersion, load_lock
from pyflayer.data.loader import McData, ProtocolSchema, default_data_dir
from pyflayer.data.paths import bundled_data_dir, default_cache_dir
from pyflayer.data.registries import (
    Biome,
    BiomeRegistry,
    Block,
    BlockRegistry,
    Effect,
    EffectRegistry,
    Entity,
    EntityRegistry,
    Food,
    FoodRegistry,
    Item,
    ItemRegistry,
    Registry,
)
from pyflayer.data.shapes import ShapeTable
from pyflayer.data.versions import (
    Version,
    VersionInfo,
    available_versions,
    family_for_protocol,
    protocol_for,
    version_for_protocol,
    version_key,
)

__all__ = [
    "Biome",
    "BiomeRegistry",
    "Block",
    "BlockRegistry",
    "DataFetcher",
    "DataLock",
    "Effect",
    "EffectRegistry",
    "Entity",
    "EntityRegistry",
    "Features",
    "Food",
    "FoodRegistry",
    "Item",
    "ItemRegistry",
    "LockedFile",
    "LockedVersion",
    "McData",
    "ProtocolSchema",
    "Registry",
    "ShapeTable",
    "Version",
    "VersionInfo",
    "available_versions",
    "bundled_data_dir",
    "default_cache_dir",
    "default_data_dir",
    "family_for_protocol",
    "load_lock",
    "protocol_for",
    "version_for_protocol",
    "version_key",
]
