---
description: Physics tick, action lifecycle and pathfinding events with payload tables.
---

# Actions and pathfinding events

## What you'll learn

- When action lifecycle events fire and what their string fields mean.
- Which path events come from `GoTo` versus the executor.
- How to use `PhysicsTickEvent` for tick-aligned logic.

---

## `PhysicsTickEvent` → `on_physics_tick`

**Fires when:** one physics tick completed and its movement packet (if any) was sent.

| Field | Type | Description |
|---|---|---|
| `tick` | `int` | Driver tick counter. |
| `position` | `Vec3` | Position after the tick. |
| `on_ground` | `bool` | Whether the tick ended on the ground. |

```python tab="Decorator"
@bot.event
async def on_physics_tick(event: PhysicsTickEvent) -> None:
    if event.tick % 20 == 0:
        print("one second at", event.position)
```

```python tab="Waiter"
event = await bot.wait_for(PhysicsTickEvent, timeout=5)
```

**Notes:** No event is emitted while the bot is not spawned, is dead, the current chunk is
unloaded, or a teleport confirmation tick is being handled.

---

## `ActionStartedEvent` → `on_action_started`

**Fires when:** an action acquired its resources and started running.

| Field | Type | Description |
|---|---|---|
| `action` | `str` | Action name (`"goto"`, `"dig"`, …). |
| `priority` | `str` | Priority class name. |
| `resources` | `int` | Resource bitmask. |

```python tab="Decorator"
@bot.event
async def on_action_started(event: ActionStartedEvent) -> None:
    print(event.action, event.priority, event.resources)
```

```python tab="Waiter"
event = await bot.wait_for(ActionStartedEvent, timeout=10)
```

**Notes:** Dispatched by the scheduler, not by `Action.run()` itself, so it also covers custom
actions.

---

## `ActionFinishedEvent` → `on_action_finished`

**Fires when:** an action reaches a terminal state.

| Field | Type | Description |
|---|---|---|
| `action` | `str` | Action name. |
| `state` | `str` | `done`, `cancelled`, `preempted` or `failed`. |
| `duration` | `float` | Wall-clock seconds from start to finish. |
| `error` | `str \| None` | Error text for failures/preemption. |

```python tab="Decorator"
@bot.event
async def on_action_finished(event: ActionFinishedEvent) -> None:
    print(event.action, event.state, event.duration, event.error)
```

```python tab="Waiter"
event = await bot.wait_for(ActionFinishedEvent, timeout=60)
```

**Notes:** Emitted even when the action was cancelled or preempted.

---

## `ActionPreemptedEvent` → `on_action_preempted`

**Fires when:** a higher-priority action takes a lease away from a running action.

| Field | Type | Description |
|---|---|---|
| `action` | `str` | The action that lost the lease. |
| `by` | `str \| None` | The action that took over, if known. |

```python tab="Decorator"
@bot.event
async def on_action_preempted(event: ActionPreemptedEvent) -> None:
    print(event.action, "preempted by", event.by)
```

```python tab="Waiter"
event = await bot.wait_for(ActionPreemptedEvent, timeout=60)
```

**Notes:** Followed by an `ActionFinishedEvent` with `state="preempted"` for the victim.

---

## `PathStartedEvent` → `on_path_started`

**Fires when:** `GoTo` finishes planning and begins executing. It is dispatched by `GoTo`, not by
`PathExecutor` used directly.

| Field | Type | Description |
|---|---|---|
| `goal` | `object` | The `Goal` being pursued. |
| `complete` | `bool` | Whether the plan reached the goal. |
| `length` | `int` | Number of waypoints. |

```python tab="Decorator"
@bot.event
async def on_path_started(event: PathStartedEvent) -> None:
    print("path", event.length, "complete=", event.complete)
```

```python tab="Waiter"
event = await bot.wait_for(PathStartedEvent, timeout=30)
```

**Notes:** A partial path can start when `allow_partial=True`; `complete` is then `False`.

---

## `PathUpdatedEvent` → `on_path_updated`

**Fires when:** the executor reaches a waypoint.

| Field | Type | Description |
|---|---|---|
| `position` | `object` (`Vec3`) | Bot position at the waypoint. |
| `waypoint` | `object` (`BlockPos`) | The waypoint reached. |

```python tab="Decorator"
@bot.event
async def on_path_updated(event: PathUpdatedEvent) -> None:
    print("waypoint", event.waypoint)
```

```python tab="Waiter"
event = await bot.wait_for(PathUpdatedEvent, timeout=30)
```

**Notes:** Not emitted for the start waypoint (`points[1:]` only).

---

## `PathResetEvent` → `on_path_reset`

**Fires when:** the executor abandons a path because a step raised (stuck, failed or cancelled).

| Field | Type | Description |
|---|---|---|
| `reason` | `str` | Error text. |

```python tab="Decorator"
@bot.event
async def on_path_reset(event: PathResetEvent) -> None:
    print("path abandoned:", event.reason)
```

```python tab="Waiter"
event = await bot.wait_for(PathResetEvent, timeout=60)
```

**Notes:** The original exception is re-raised to the action, so the handle also fails.

---

## `GoalReachedEvent` → `on_goal_reached`

**Fires when:** the executor reaches the final waypoint.

| Field | Type | Description |
|---|---|---|
| `goal` | `object` | Currently the final waypoint (`BlockPos`), despite the field name. |

```python tab="Decorator"
@bot.event
async def on_goal_reached(event: GoalReachedEvent) -> None:
    print("arrived at", event.goal)
```

```python tab="Waiter"
event = await bot.wait_for(GoalReachedEvent, timeout=120)
```

**Notes:** Dispatched by the executor for any path it follows. For a partial path it fires at the
partial end. See [DOC_ISSUES](../../DOC_ISSUES.md) for the naming mismatch between `goal` and its
actual value.

## Next steps

- [Pathfinding and actions](../../concepts/pathfinding-actions.md)
- [Actions API](../api/actions.md)
- [Pathfinding API](../api/pathfinding.md)
