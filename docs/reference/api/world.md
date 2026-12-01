---
description: API reference for World, chunks, sections, block states, entities, raycasting, snapshots and shared stores.
---

# World API

## What you'll learn

- The mutable world surface and its error behaviour.
- Chunk, section and palette types.
- Entity tracking methods.
- Snapshots and refcounted stores used by swarms.

## `World`

`World(mc, *, min_y=0, height=256, dimension=0)`.

| Member | Signature | Notes |
|---|---|---|
| `apply_chunk` | `(column)` | Insert or replace a column. |
| `unload_chunk` | `(pos) -> ChunkColumn \| None` | Remove and return. |
| `is_loaded` | `(pos: ChunkPos) -> bool` | |
| `clear` | `()` | Drop every chunk. |
| `set_dimension` | `(dimension)` | Rebind state resolution. |
| `block_state_id` | `(pos) -> int` | Raises `ChunkNotLoaded`/`OutOfWorldBounds`. |
| `block_state_id_or` | `(pos, default) -> int` | Safe variant. |
| `block_at` | `(pos) -> BlockState` | Cached per state id. |
| `collision_boxes` | `(pos) -> tuple[AABB, ...]` | |
| `block_entity_at` | `(pos) -> dict \| None` | |
| `section_at` | `(pos) -> ChunkSection \| None` | |
| `set_block_state` | `(pos, state_id, *, source=None) -> bool` | `False` for no-op/unloaded. |
| `apply_multi_block_change` | `(chunk_pos, changes)` | Returns `(pos, old, new)` tuples. |
| `find_blocks` | `(matching, *, within=32.0, around=None, count=1)` | Name, state id or predicate. |
| `raycast` | `(origin, direction, max_dist, *, include_fluids=False)` | `RayHit \| None`. |
| `snapshot` | `(bounds=None) -> WorldSnapshot` | Immutable, worker-safe. |
| `iter_columns` | `() -> Iterable[ChunkColumn]` | |

```python
from pyflayer.models import BlockPos, Vec3

state = bot.world.block_at(BlockPos(0, 64, 0))
hits = bot.world.find_blocks("stone", within=8, around=bot.position, count=3)
hit = bot.world.raycast(bot.position, Vec3(0, -1, 0), 5.0)
```

**Raises:** `ChunkNotLoaded`, `OutOfWorldBounds` (strict readers only).

## `BlockState`

Fields: `state_id`, `block_id`, `metadata`, `name`, `block` (`Block | None`).

| Member | Summary |
|---|---|
| `is_air` | `block_id == 0`. |
| `collision_boxes(mc)` | Collision `AABB`s for this state. |
| `from_legacy(state_id, mc)` | Resolve a 1.8 `(id << 4) \| meta` state. |

```python
from pyflayer.world.block import BlockState

state = BlockState.from_legacy(1 << 4, bot.world.mc)
assert state.name == "stone"
```

## Chunks and sections

`ChunkColumn` fields include `pos`, `sections`, `min_y`, `block_entities`, `version`. Key methods:
`section_for_y`, `block_state_id(local_x, world_y, local_z)`, `with_block`, `apply_block_in_place`,
`copy`, `from_legacy`, `with_legacy_update`, `block_entity_at`.

`ChunkSection` fields: `blocks` (`PalettedContainer`), `non_air`, `block_light`, `sky_light`.
Methods: `state_at`, `with_state`, `states`, `block_light_at`, `sky_light_at`.

`PalettedContainer`: `single`, `direct`, `from_legacy`, `get`, `with_set`, `with_sets`,
`to_array`, `non_air`, `decode`. 1.8 uses a direct `uint16` array.

```python
column = bot.world.chunks[ChunkPos(0, 0)]
print(column.non_air, column.section_count)
section = column.section_for_y(64)
print(section.state_at(0, 0, 0) if section else "absent")
```

## Entities

`EntityTracker`:

| Method | Summary |
|---|---|
| `get(entity_id)` | By runtime id. |
| `by_uuid(uuid)` | Player entity by UUID. |
| `all()` | All tracked entities. |
| `spawn(entity_id, **fields)` | Create or replace. |
| `move_relative`, `look`, `move_look`, `teleport` | Movement updates. |
| `set_velocity`, `set_metadata`, `set_equipment`, `set_head_yaw` | Other updates. |
| `attach(entity_id, vehicle_id, *, leash=False)` | Vehicle/leash. |
| `set_name(uuid, name)` | Backfill a player name. |
| `remove`, `remove_many`, `clear` | Removal. |

`Entity` fields: `entity_id`, `type_id`, `type_name`, `uuid`, `name`, `position`, `yaw`, `pitch`,
`head_yaw`, `velocity`, `on_ground`, `metadata`, `equipment`, `vehicle_id`, `mount`; properties
`block_pos`, `is_player`.

## Raycasting

`raycast(world, origin, direction, max_dist, *, include_fluids=False) -> RayHit | None`.

`RayHit`: `pos`, `state_id`, `distance`, `face` (`Face | None`).

## Snapshots

`WorldSnapshot` implements the reader contract: `is_loaded`, `block_state_id`,
`block_state_id_or`, `block_at`, `collision_boxes`, `iter_columns`. `Bounds` optionally limits which
chunks are copied (`contains_chunk`, `minimum`, `maximum`).

## Shared stores (swarm)

`WorldKey(server, dimension)` identifies one shared world. `ChunkStore` is refcounted:
`acquire`, `release`, `put`, `get`, `replace`, `release_all`, `stats`, `apply_block`, `chunks`,
`refcount`.

`SharedWorld` is a bot's view over a store: `apply_chunk`, `unload_chunk`, `clear`,
`set_dimension`, `detach`, `is_loaded`, `block_state_id`, `set_block_state`,
`apply_multi_block_change`, `find_blocks`, `snapshot`, `held`, `store`, `bot_id`,
`referenced_chunks`.

`SharedWorldRegistry` owns stores: `store(dimension)`, `view(bot_id, dimension)`, `release(view)`,
`clear()`, `stats()`.

## Exhaustive reference

::: pyflayer.world.world

::: pyflayer.world.block

::: pyflayer.world.chunk

::: pyflayer.world.section

::: pyflayer.world.palette

::: pyflayer.world.entities

::: pyflayer.world.raycast

::: pyflayer.world.view

::: pyflayer.world.store

## Next steps

- [Concepts: world state](../../concepts/world.md)
- [World and entity events](../events/world.md)
- [Physics API](physics.md)
