---
description: Chunk, block and entity events with firing rules and payload tables.
---

# World and entities

## What you'll learn

- When chunk and block events fire (and when they do not).
- What an `Entity` payload contains.
- Why `ChunkUnloadEvent` is reserved.

---

## `ChunkLoadEvent` → `on_chunk_load`

**Fires when:** a chunk column was decoded and inserted or updated in the world, for both single
chunk packets and chunk-bulk entries.

| Field | Type | Description |
|---|---|---|
| `pos` | `object` (a `ChunkPos`) | Chunk column position. |
| `sections` | `int` | Number of present sections. |
| `non_air` | `int` | Non-air block count in the column. |

```python tab="Decorator"
@bot.event
async def on_chunk_load(event: ChunkLoadEvent) -> None:
    print(event.pos, event.sections, event.non_air)
```

```python tab="Waiter"
event = await bot.wait_for(ChunkLoadEvent, timeout=30)
```

**Notes:** A partial (non-ground-up) chunk update also produces this event for the updated column.

---

## `ChunkUnloadEvent` → `on_chunk_unload`

**Fires when:** documented as "a chunk column was removed". **In the current `Bot`, it never
fires:** respawn and disconnect clear the world without dispatching it.

| Field | Type | Description |
|---|---|---|
| `pos` | `object` (a `ChunkPos`) | Chunk column position. |

```python tab="Decorator"
@bot.event
async def on_chunk_unload(event: ChunkUnloadEvent) -> None:
    ...
```

```python tab="Waiter"
event = await bot.wait_for(ChunkUnloadEvent, timeout=30)   # will time out with the current Bot
```

**Notes:** Reserved for a future explicit unload path. See [DOC_ISSUES](../../DOC_ISSUES.md).

---

## `BlockUpdateEvent` → `on_block_update`

**Fires when:** a block change actually modifies the world. Fired for single-block changes and once
per entry of a multi-block change.

| Field | Type | Description |
|---|---|---|
| `pos` | `object` (a `BlockPos`) | Block position. |
| `state_id` | `int` | New 1.8 state id `(block_id << 4) \| metadata`. |
| `old_state_id` | `int` | Previous state id. |

```python tab="Decorator"
@bot.event
async def on_block_update(event: BlockUpdateEvent) -> None:
    print(event.pos, event.old_state_id, "->", event.state_id)
```

```python tab="Waiter"
event = await bot.wait_for(
    BlockUpdateEvent,
    check=lambda e: e.pos == expected_pos,
    timeout=30,
)
```

**Notes:** Not emitted for no-op writes or when the chunk is unloaded. `old_state_id` is read before
the write.

---

## `EntitySpawnEvent` → `on_entity_spawn`

**Fires when:** a spawn-object, spawn-living or named-entity (player) packet creates or replaces a
tracked entity.

| Field | Type | Description |
|---|---|---|
| `entity` | `Entity` | The tracked entity. |

`Entity` highlights:

| Attribute | Type | Meaning |
|---|---|---|
| `entity_id` | `int` | Runtime id. |
| `type_id` | `int \| None` | Entity type id. |
| `type_name` | `str \| None` | `"player"` for named spawns. |
| `uuid` | `str \| None` | Player UUID when known. |
| `name` | `str \| None` | Player name when the tab list provided it. |
| `position` | `Vec3` | Current position. |
| `yaw` / `pitch` / `head_yaw` | `float` | Rotation. |
| `velocity` | `Vec3` | Velocity. |
| `metadata` | `dict[int, Any]` | Merged metadata. |
| `equipment` | `dict[int, ItemStack]` | Equipment slots. |

```python tab="Decorator"
@bot.event
async def on_entity_spawn(event: EntitySpawnEvent) -> None:
    e = event.entity
    if e.is_player():
        print("player", e.name, "at", e.position)
```

```python tab="Waiter"
event = await bot.wait_for(EntitySpawnEvent, timeout=60)
```

**Notes:** A player entity may spawn before the tab list supplies its name; `EntityTracker.set_name`
backfills it later.

---

## `EntityMoveEvent` → `on_entity_move`

**Fires when:** any movement-style packet updates a tracked entity: relative move, look, move+look,
absolute teleport, or velocity.

| Field | Type | Description |
|---|---|---|
| `entity` | `Entity` | The updated entity. |
| `old_position` | `object \| None` | Reserved; currently `None`. |

```python tab="Decorator"
@bot.event
async def on_entity_move(event: EntityMoveEvent) -> None:
    print(event.entity.entity_id, event.entity.position)
```

```python tab="Waiter"
event = await bot.wait_for(EntityMoveEvent, timeout=60)
```

**Notes:** Look-only packets also fire this event. Relative moves use 1/32-block units internally.

---

## `EntityGoneEvent` → `on_entity_gone`

**Fires when:** a destroy-entities packet removes tracked entities. One event per entity that
existed.

| Field | Type | Description |
|---|---|---|
| `entity` | `Entity` | The removed entity (last known state). |

```python tab="Decorator"
@bot.event
async def on_entity_gone(event: EntityGoneEvent) -> None:
    print("gone", event.entity.entity_id)
```

```python tab="Waiter"
event = await bot.wait_for(EntityGoneEvent, timeout=60)
```

**Notes:** Destroying an unknown id produces no event.

---

## `EntityMetadataEvent` → `on_entity_metadata`

**Fires when:** an entity-metadata packet updates a tracked entity. The payload is the merged
metadata, not only the changed keys.

| Field | Type | Description |
|---|---|---|
| `entity_id` | `int` | Runtime entity id. |
| `metadata` | `object` (a `dict[int, Any]`) | Merged metadata snapshot. |

```python tab="Decorator"
@bot.event
async def on_entity_metadata(event: EntityMetadataEvent) -> None:
    print(event.entity_id, event.metadata)
```

```python tab="Waiter"
event = await bot.wait_for(EntityMetadataEvent, timeout=60)
```

**Notes:** Metadata is not interpreted beyond key/value decoding; 1.8 metadata keys and value types
depend on the entity.

## Next steps

- [World state](../../concepts/world.md) — chunk and entity model.
- [Actions and pathfinding](actions.md) — the next event group.
- [World API](../api/world.md) — entity tracker methods.
