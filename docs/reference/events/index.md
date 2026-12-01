---
description: Every mcflayer event, with firing conditions, handler names, payload tables and examples.
---

# Event Reference

## What you'll learn

- Every event in the public catalog and the handler name it maps to.
- Exactly when each event fires.
- The payload fields and their types.
- Two ways to register each handler.

## How to read these pages

Every event is a frozen dataclass subclassing `Event`. Handler names are derived mechanically:
drop the `Event` suffix, lowercase, prefix `on_`.

```python
# Style 1: decorator (name must match)
@bot.event
async def on_chat(event: ChatEvent) -> None:
    ...

# Style 2: await one occurrence
event = await bot.wait_for(ChatEvent, timeout=30)
```

The pages are grouped by area:

| Page | Events |
|---|---|
| [Lifecycle and session](lifecycle.md) | `Connect`, `Login`, `Join`, `Spawn`, `Respawn`, `Death`, `Health`, `Kick`, `Disconnect`, `Error`, `DimensionChange`, `Experience` |
| [Chat and players](chat.md) | `Chat`, `PlayerInfo`, `InventoryChanged` |
| [World and entities](world.md) | `ChunkLoad`, `ChunkUnload`, `BlockUpdate`, `EntitySpawn`, `EntityMove`, `EntityGone`, `EntityMetadata` |
| [Actions and pathfinding](actions.md) | `PhysicsTick`, `ActionStarted`, `ActionFinished`, `ActionPreempted`, `PathStarted`, `PathUpdated`, `PathReset`, `GoalReached` |

Cluster and coordination events are documented with the swarm API:

| Event | Handler | Bus |
|---|---|---|
| `BotSpawnEvent` | `on_bot_spawn` | `cluster.events` |
| `BotKickedEvent` | `on_bot_kicked` | `cluster.events` |
| `BotReconnectEvent` | `on_bot_reconnect` | `cluster.events` |
| `BotErrorEvent` | `on_bot_error` | `cluster.events` |
| `BlackboardChangedEvent` | `on_blackboard_changed` | `cluster.blackboard.events` |

## Complete catalog

`EVENT_CATALOG` maps every event class by name. `event_for_name("on_chat")` resolves a handler name
back to `ChatEvent`.

| Event | Handler | Carries |
|---|---|---|
| `ConnectEvent` | `on_connect` | host, port, protocol |
| `LoginEvent` | `on_login` | username, uuid |
| `JoinEvent` | `on_join` | entity id, game mode, dimension, difficulty, max players, level type |
| `SpawnEvent` | `on_spawn` | position, yaw, pitch |
| `RespawnEvent` | `on_respawn` | dimension |
| `DeathEvent` | `on_death` | health |
| `HealthEvent` | `on_health` | health, food, saturation |
| `ChatEvent` | `on_chat` | `ChatMessage` |
| `PlayerInfoEvent` | `on_player_info` | action, uuid, name, ping, game mode, display name |
| `KickEvent` | `on_kick` | reason component, reason text |
| `DisconnectEvent` | `on_disconnect` | reason string, optional error |
| `ErrorEvent` | `on_error` | event, listener, exception |
| `ChunkLoadEvent` | `on_chunk_load` | chunk pos, sections, non-air |
| `ChunkUnloadEvent` | `on_chunk_unload` | chunk pos |
| `BlockUpdateEvent` | `on_block_update` | pos, new state id, old state id |
| `EntitySpawnEvent` | `on_entity_spawn` | entity |
| `EntityMoveEvent` | `on_entity_move` | entity, optional old position |
| `EntityGoneEvent` | `on_entity_gone` | entity |
| `EntityMetadataEvent` | `on_entity_metadata` | entity id, metadata |
| `InventoryChangedEvent` | `on_inventory_changed` | window id, slot, item |
| `DimensionChangeEvent` | `on_dimension_change` | dimension, previous |
| `ExperienceEvent` | `on_experience` | bar, level, total |
| `PhysicsTickEvent` | `on_physics_tick` | tick, position, on ground |
| `ActionStartedEvent` | `on_action_started` | action, priority, resources |
| `ActionFinishedEvent` | `on_action_finished` | action, state, duration, error |
| `ActionPreemptedEvent` | `on_action_preempted` | action, by |
| `PathStartedEvent` | `on_path_started` | goal, complete, length |
| `PathUpdatedEvent` | `on_path_updated` | position, waypoint |
| `PathResetEvent` | `on_path_reset` | reason |
| `GoalReachedEvent` | `on_goal_reached` | goal |

## Gotchas that apply to every event

!!! warning "Events are not replayed"
    A subscription sees only events dispatched after it is registered. Use
    `bot.wait_for(..., timeout=)` before triggering an action, or `bot.expect()` when the action is
    started after registration.

!!! warning "Handlers are concurrent"
    Async handlers are scheduled as tasks and may overlap. Use a lock or a queue if ordering matters.

!!! warning "`ChunkUnloadEvent` is cataloged but not emitted by `Bot`"
    The `Bot` currently never dispatches `ChunkUnloadEvent` when it drops a column (for example on
    respawn or disconnect). Treat it as reserved. See [DOC_ISSUES](../../DOC_ISSUES.md).

## Next steps

- [Lifecycle and session](lifecycle.md)
- [Chat and players](chat.md)
- [World and entities](world.md)
- [Actions and pathfinding](actions.md)
