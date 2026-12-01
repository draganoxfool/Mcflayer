---
description: How mcflayer stores chunks and block states, tracks entities, and answers world queries.
---

# World state

## What you'll learn

- How 1.8 chunks and block state ids are represented.
- How to read blocks, find blocks and raycast.
- What the chunk, block and entity events mean.
- Why the world is only mutated on the event loop, and how snapshots solve that.

## The model

```mermaid
flowchart TB
    Packet[Chunk / block packet] --> Bot
    Bot --> Column[ChunkColumn 16x256x16]
    Column --> Section[ChunkSection 16x16x16]
    Section --> Container[PalettedContainer<br/>DIRECT for 1.8]
    Bot --> Tracker[EntityTracker]
    World --> Columns[dict ChunkPos -> ChunkColumn]
    Column --> World
    World --> Snapshot[WorldSnapshot<br/>immutable, worker-safe]
```

| Object | Meaning |
|---|---|
| `World` | Mutable map of chunk columns for one dimension. |
| `ChunkColumn` | A 16×256×16 column, made of up to 16 sections. |
| `ChunkSection` | A 16×16×16 immutable section with block states and light. |
| `PalettedContainer` | Block storage. 1.8 uses a `DIRECT` `uint16` array. |
| `BlockState` | A resolved state id: block id, metadata, name and collision boxes. |
| `EntityTracker` | Every entity or player visible to the bot. |
| `WorldSnapshot` | Immutable chunk copy used by off-loop pathfinding. |

## Block state ids

For 1.8, a **state id** packs block id and metadata:

```text
state_id = (block_id << 4) | (metadata & 0x0F)
```

```python
from pyflayer import BlockPos
from pyflayer.world.block import BlockState

state_id = bot.world.block_state_id(BlockPos(0, 64, 0))
state = BlockState.from_legacy(state_id, bot.world.mc)
print(state.name, state.metadata, state.is_air, state.collision_boxes(bot.world.mc))
```

`World.block_at()` does the resolution and caches one `BlockState` per state id:

```python
state = bot.world.block_at(bot.position.floored().offset(0, -1, 0))
print("standing on", state.name)
```

## Reading blocks

| Method | Behaviour |
|---|---|
| `world.block_state_id(pos)` | Raises `ChunkNotLoaded` / `OutOfWorldBounds`. |
| `world.block_state_id_or(pos, default)` | Returns `default` instead of raising. |
| `world.block_at(pos)` | Resolved `BlockState`. |
| `world.collision_boxes(pos)` | Collision `AABB` tuple (empty for unloaded). |
| `world.is_loaded(chunk_pos)` | Whether the chunk column is present. |
| `world.block_entity_at(pos)` | Block-entity NBT dict, or `None`. |

Use the `_or` form for speculative queries (physics, pathfinding) where an unloaded chunk must not
crash:

```python
state_id = bot.world.block_state_id_or(pos, 0)   # 0 == air
```

## Finding blocks

`find_blocks` searches **loaded chunks** within a radius and returns the nearest matches:

```python
ores = bot.find_blocks("diamond_ore", within=16.0, count=5)
logs = bot.world.find_blocks("log", within=32.0, around=bot.position, count=10)
```

`matching` may be:

- a **block name** (`"stone"`, `"diamond_ore"`) resolved through `McData`;
- an **exact state id** (metadata included);
- a **predicate** over state ids: `lambda state_id: state_id >> 4 == 1`.

Results are sorted by distance and then position, so repeated calls are deterministic. Unloaded
chunks and out-of-range hits are skipped; a miss returns `[]`, not an error.

!!! warning "Chunks stream in"
    A freshly spawned bot has a small loaded area. Wait a moment after `SpawnEvent` (or watch
    `ChunkLoadEvent`) before scanning far away. The server controls view distance; the default
    client settings request a small distance.

## Raycasting

```python
from pyflayer.models import Vec3

hit = bot.world.raycast(
    origin=bot.position,          # or an eye position
    direction=Vec3(0, -1, 0),     # straight down
    max_dist=6.0,
)
if hit is not None:
    print(hit.pos, hit.state_id, hit.face, hit.distance)
```

`raycast()` is a DDA march over collision shapes. Fluids are ignored unless
`include_fluids=True`. `RayHit.face` is the face the ray entered, or `None` for an origin inside a
block.

## Entities

`bot.entities` tracks non-player and player entities. Player names are attached when the tab list
provides them.

```python
for entity in bot.entities.all():
    if entity.is_player():
        print(entity.name, entity.position, entity.yaw, entity.pitch)
```

| Event | When |
|---|---|
| `EntitySpawnEvent` | Any spawn packet, including named players. |
| `EntityMoveEvent` | Relative move, look, teleport or velocity. |
| `EntityMetadataEvent` | Metadata merge. |
| `EntityGoneEvent` | Destroy packet removes one or more entities. |

Entity positions arrive as fixed-point values; the tracker converts them. Use
`entity.block_pos` for the containing `BlockPos`.

## Chunk and block events

```python
@bot.event
async def on_chunk_load(event: ChunkLoadEvent) -> None:
    print("chunk", event.pos, "sections", event.sections, "non-air", event.non_air)

@bot.event
async def on_block_update(event: BlockUpdateEvent) -> None:
    print("block", event.pos, event.old_state_id, "->", event.state_id)
```

`BlockUpdateEvent` is dispatched for single-block changes and for each entry of a multi-block
change. It is **not** dispatched when `World.set_block_state()` is a no-op or the chunk is
unloaded.

## Dimensions and respawn

On respawn the bot clears the world, sets the new dimension, clears entities and resets physics.
`DimensionChangeEvent` fires only when the dimension id actually changes. Dimensions determine sky
light decoding and data-driven block resolution.

## Snapshots and thread safety

`World` mutates only on the event loop. To read from a worker thread (the pathfinder does this),
take an immutable snapshot:

```python
snapshot = bot.world.snapshot()
# snapshot.block_state_id_or(pos, 0) is safe to call off-loop
```

`WorldSnapshot` shares immutable sections with the live world, so snapshots are cheap until a block
changes (then a new section is produced). A `Bounds` argument limits which chunks are copied.

## Gotchas

!!! warning "A block name is not a state id"
    `find_blocks("stone")` matches every metadata variant of stone. `find_blocks(16)` matches only
    state id 16 (stone with metadata 0).

!!! warning "Air is not "missing""
    Unloaded chunks and out-of-bounds positions are **not** air. Use
    `block_state_id_or(pos, 0)` only when treating missing data as air is acceptable.

## Next steps

- [Physics](physics.md) — how the world is used for collision and movement.
- [Pathfinding and actions](pathfinding-actions.md) — snapshots and A*.
- [World API](../reference/api/world.md) — every method and attribute.
