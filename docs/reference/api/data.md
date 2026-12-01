---
description: API reference for minecraft-data snapshots, registries, feature flags, versions, collision shapes and schemas.
---

# Data and versions API

## What you'll learn

- How to load and query a `McData` snapshot.
- The feature-flag fields used by version-gated code.
- Registry lookups for blocks, items, entities, biomes, effects and foods.
- Version parsing and protocol mapping helpers.

## `McData`

`McData.load(version, *, edition="pc")` caches and returns an immutable snapshot.

```python
from pyflayer import McData

mc = McData.load("1.8.9")        # or McData.load(47)
print(mc.version.minecraft_version, mc.version.protocol)
```

| Field | Type |
|---|---|
| `version` | `Version` |
| `features` | `Features` |
| `blocks` | `BlockRegistry` |
| `items` | `ItemRegistry` |
| `entities` | `EntityRegistry` |
| `biomes` | `BiomeRegistry` |
| `effects` | `EffectRegistry` |
| `foods` | `FoodRegistry` |
| `shapes` | `ShapeTable` |
| `protocol` | `ProtocolSchema` |

| Method | Summary |
|---|---|
| `supports(feature)` | Shortcut for `features.supports(feature)`. |
| `collision_boxes(state_id)` | Collision boxes for a legacy or modern state id. |

**Raises:** `UnsupportedVersion` / `DataError` when data is missing or malformed.

## `Features`

Boolean capabilities for a version, built with `Features.for_version(version_or_protocol)`.

| Field | Meaning |
|---|---|
| `version`, `protocol` | Resolved identity. |
| `position_packed_xzy` | Position packing order (1.14+). |
| `network_nbt_nameless` | Network NBT has no root name (1.20.2+). |
| `slot_item_id_varint` | Slot item ids as VarInt (1.13+). |
| `item_components` | Structured item components (1.20.5+). |
| `block_state_ids` | Global block state ids (1.13+). |
| `configuration_state` | Configuration connection state (1.20.2+). |
| `chunk_batches` | Batched chunk packets (1.20.2+). |
| `palette_non_spanning` | Palette indices may not span longs. |
| `login_start_uuid` | Login Start carries a UUID (1.19.3+). |
| `compression_supported` | Compression is available. |
| `teleport_confirm` | Teleport confirmation ids (1.9+). |
| `tick_end` | Tick-end packet. |
| `chunk_data_no_length_prefix` | Chunk data omits a length prefix. |
| `chunk_fluid_count` | Chunk data includes fluid count. |
| `modern_chat` | Modern chat/signing. |
| `world_min_y`, `world_height` | Vertical bounds. |

Methods: `supports(name) -> bool` (unknown is `False`), `as_dict() -> dict[str, bool]`.

```python
from pyflayer import Features

assert Features.for_version("1.8.9").teleport_confirm is False
assert Features.for_version(765).teleport_confirm is True
```

## Registries

Every registry exposes `get(key, default=None)`, `by_name()`, `by_id()`, `names()`.

| Entry type | Fields |
|---|---|
| `Block` | `id`, `name`, `display_name`, `hardness`, `resistance`, `stack_size`, `diggable`, `transparent`, `emit_light`, `filter_light`, `bounding_box`, `min_state_id`, `max_state_id`, `default_state_id` |
| `Item` | `id`, `name`, `display_name`, `stack_size`, `max_durability` |
| `Entity` | `id`, `name`, `display_name`, `kind`, `category`, `width`, `height` |
| `Biome` | `id`, `name`, `display_name`, `category`, `dimension`, `temperature`, `rainfall`, `depth`, `color` |
| `Effect` | `id`, `name`, `display_name`, `kind` |
| `Food` | `id`, `name`, `display_name`, `stack_size`, `food_points`, `saturation`, `effective_quality`, `saturation_ratio` |

`BlockRegistry` adds `modern`, `from_state_id`, `block_for_state`, `state_range`, `legacy_state_id`,
`from_legacy_state_id`, `state_id(name, metadata=0)`, and `from_json`.

```python
stone = mc.blocks.get("stone")
print(stone.id, stone.hardness, mc.blocks.state_id("stone", metadata=0))
item = mc.items.get(1)
print(item.name, item.display_name)
```

## Versions

| Function | Summary |
|---|---|
| `normalize(version)` | Normalize aliases (`1.8.9` → `1.8`). |
| `version_key(version_or_protocol)` | Data key for a version string or protocol. |
| `parse_version(version)` | `"x.y[.z]"` → 3-tuple. |
| `protocol_for(version_or_protocol)` | Protocol number. |
| `version_for_protocol(protocol)` | Data key. |

`Version` fields: `key`, `minecraft_version`, `protocol`, `major_version`, `data_version`,
`release_type`, `family`, `name`; properties `display_name`, `data_key`, `is_release`; method
`supports(feature)` and classmethod `for_data_key(...)`.

```python
from pyflayer import version_for_protocol, protocol_for

assert protocol_for("1.8.9") == 47
assert version_for_protocol(47) == "1.8"
```

## Version adapters

`pyflayer.versions.base.VersionAdapter(mc)` is the interface the core uses instead of branching on
protocol numbers. An adapter owns the rules `protocol.json` cannot express for a version family:
chunk decoding, block-state mapping, entity position/rotation/metadata shapes, chat and login field
construction, and the physics profile.

| Member | Summary |
|---|---|
| `version` | The `Version` being adapted. |
| `supports(feature)` | Whether this family implements a feature. |
| `decode_chunk(...)` / `decode_bulk_chunks(...)` | Chunk payload decoding. |
| `block_state_id(fields)` / `block_state(state_id)` | Block-state mapping. |
| `multi_block_changes(fields)` | Normalize multi-block changes. |
| `fixed_position`, `rotation`, `velocity`, `metadata` | Entity field decoding. |
| `chat_fields`, `login_start_fields` | Outbound field construction. |
| `physics_profile()` | `PhysicsProfile` constants for the family. |

`BlockChange` (a chunk plus local offset) and `PhysicsProfile` (movement constants) are the value
types. Unimplemented methods raise `UnsupportedFeatureError` naming the feature and version rather
than silently no-oping.

```python
from pyflayer.data import McData
from pyflayer.versions.base import VersionAdapter

adapter = VersionAdapter(McData.load("1.8.9"))
print(adapter.version.display_name, adapter.supports("chunk_bulk"))
```

## Support tiers and adapters

Support is expressed as evidence-backed tiers loaded from `data/pc/common/tiers.json`:

| Tier | Meaning |
|---|---|
| `Tier.SUPPORTED` | Full Bot API, tested against a real server in CI. |
| `Tier.PROTOCOL_COMPATIBLE` | Protocol-compatible: codecs golden-tested, login and basic play verified. Missing features raise `UnsupportedFeatureError`. |
| `Tier.DATA_ONLY` | Data only: data loads and codecs generate, not verified live. |

| Function | Summary |
|---|---|
| `tier_for(version)` | Tier for a version string, protocol or `Version`, or `None` when absent. |
| `supported_versions(max_tier=2)` | Versions at or below a tier. |
| `require_tier(version, maximum=2)` | Raise `UnsupportedVersion` unless the tier qualifies. |
| `adapter_for(mc)` | Hand-written family adapter for a loaded `McData`. |
| `resolve_server_status(status)` | Map a status ping to a usable `Version`, or raise. |

```python
from pyflayer.versions import adapter_for, supported_versions, tier_for
from pyflayer.data import McData

mc = McData.load("1.8.9")
print(tier_for(mc.version), adapter_for(mc).version.display_name)
print(supported_versions())
```

`V1_8Adapter` is the reference family adapter (protocol 47). A version whose family has no adapter
raises `UnsupportedFeatureError` instead of silently doing nothing.

## Collision shapes
`ShapeTable` fields: `blocks` (name → shape id or ids) and `shapes` (shape id → AABB tuple).
Methods: `from_json`, `shape_id(name, metadata=0)`, `boxes_for(name, metadata=0)`,
`boxes_for_state(state_id, blocks)`, `boxes_for_legacy_state(...)`, `state_count()`.

`SHAPE_EMPTY` and `SHAPE_FULL_BLOCK` are the common tables.

## Schemas

`pyflayer.data.schema` contains `msgspec.Struct` mirrors of the JSON files: `BlockJson`,
`BlockVariationJson`, `ItemJson`, `ItemVariationJson`, `EntityJson`, `BiomeJson`, `EffectJson`,
`FoodJson`, `VersionJson`, `CollisionShapesJson`. `ProtocolSchema` indexes a decoded
`protocol.json` with `from_json`, `types(state, direction)`, `packet_type(...)` and
`directions(state)`.

## Fetching version data

`DataFetcher` installs a version pinned in `data/versions.lock` into a commit-specific cache.
It is what `python -m pyflayer data fetch` uses.

```python
from pyflayer.data import DataFetcher

fetcher = DataFetcher.from_default()
print([row.name for row in fetcher.list_versions()])
result = fetcher.fetch("1.20.4")   # uses the network the first time
print(result.data_dir, result.downloaded, result.reused)
```

| Member | Summary |
|---|---|
| `DataFetcher.from_default(...)` | Load the packaged lock and use the platform cache. |
| `fetch(version)` | Verify or download one locked version; returns a `FetchResult`. |
| `fetch_all()` | Fetch every version in the lockfile. |
| `list_versions()` | Rows with name, protocol, tier, status and path. |
| `DataLock`, `LockedFile`, `LockedVersion` | Validated lockfile model. |
| `load_lock(path=None)`, `parse_lock(raw)` | Read or validate a lockfile. |

`fetch` raises `DataError` for a version that is not pinned, a network failure, or a size or
SHA-256 mismatch. It never writes an unverified payload. Use the returned `data_dir` (or the
`PYFLAYER_DATA_DIR` printed by the CLI) to load it.

## Data directory

`default_data_dir()` returns `PYFLAYER_DATA_DIR` when set, otherwise the bundled
data directory. `bundled_data_dir()` always returns the read-only shipped data, ignoring the
environment. `default_cache_dir()` resolves `PYFLAYER_CACHE_DIR` or the platform cache.

See [Packaging and version data](../../versions/packaging.md) for the install workflow and the
integrity model.

## Exhaustive reference

::: pyflayer.data.loader

::: pyflayer.data.features

::: pyflayer.data.registries

::: pyflayer.data.versions

::: pyflayer.data.shapes

::: pyflayer.data.schema

::: pyflayer.data.paths

::: pyflayer.data.fetch

::: pyflayer.data_cli

::: pyflayer.versions.base

::: pyflayer.versions.tiers

::: pyflayer.versions.v1_8

## Next steps

- [Protocol and auth API](protocol.md)
- [World API](world.md)
- [Concepts: world state](../../concepts/world.md)
