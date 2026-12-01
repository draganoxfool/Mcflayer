---
description: The action scheduler, leases, priorities, preemption, built-in actions and A* pathfinding.
---

# Pathfinding and actions

## What you'll learn

- Why actions exist and what problem the scheduler solves.
- How priorities, resources and preemption behave.
- The built-in actions and their result types.
- How A* planning and path execution work.
- How to write a custom action safely.

## Why a scheduler

A bot has one body. If "walk to the mine" and "eat when hungry" both call `set_movement` and
`look`, the bot stutters. The scheduler turns each behaviour into an **action**, grants it a
**lease** over the resources it needs, and revokes that lease when something more important arrives.

```mermaid
flowchart LR
    A[Action submitted] --> R{Resources free?}
    R -- yes --> L[Grant lease]
    R -- no --> P{New priority > holder?}
    P -- no --> Q[Queue or reject]
    P -- yes --> X[Preempt holder]
    X --> C[checkpoint / on_preempted]
    C --> L
    L --> Run[run(lease)]
    Run --> Done[Done / failed / cancelled]
```

## Submitting actions

```python
handle = bot.actions.goto(target)     # returns an ActionHandle
path = await handle                   # wait for the result

bot.actions.dig(BlockPos(10, 64, 0))  # fire and forget
bot.actions.eat()                     # survival priority by default
bot.actions.stop()                    # cancel everything below EMERGENCY
```

`ActionHandle` is awaitable and cancellable:

```python
handle = bot.actions.goto(target)
await asyncio.sleep(2)
handle.cancel("changed my mind")
```

Awaiting a cancelled, preempted or failed action raises `ActionCancelled`, `ActionPreempted` or
`ActionFailed` respectively.

## Priorities

| `Priority` | Value | Typical use |
|---|---|---|
| `IDLE` | 0 | Cosmetic or opportunistic work |
| `BACKGROUND` | 10 | Low-value maintenance |
| `WORK` | 20 | Default: mining, building, walking |
| `USER` | 30 | Explicit user command |
| `COMBAT` | 60 | Fighting |
| `SURVIVAL` | 90 | Eating, escaping |
| `EMERGENCY` | 100 | Never preempted by normal work |

Higher wins. `SurvivalMonitor` uses `SURVIVAL` to eat when health is low.

## Resources

| `Resource` | Controls covered |
|---|---|
| `MOVEMENT` | forward/strafe/sprint/sneak |
| `LOOK` | yaw/pitch |
| `HANDS` | swing, use, place, dig |
| `WINDOW` | hotbar and container clicks |
| `CHAT` | outbound chat (if an action sends it) |

An action declares a bitmask in its class:

```python
from pyflayer.actions import Action, ActionFailed, Lease, Priority, Resource

class Wave(Action[None]):
    resources = Resource.HANDS
    name = "wave"

    async def run(self, lease: Lease) -> None:
        host = lease.scheduler.host
        for _ in range(2):
            await host.swing_arm()
            await host.clock.sleep(0.2)
```

## Preemption policies

`on_preempt` decides what happens when a higher-priority action needs the lease:

| Policy | Meaning |
|---|---|
| `ABORT` | Stop and fail; the caller sees `ActionPreempted`. |
| `RESUME` | Pause, let the other action finish, then continue from `checkpoint()`. |
| `REQUEUE` | Stop, then submit again when resources are free. |

`GoTo` uses `RESUME`. Its checkpoint is the goal, so a resumed walk re-plans from the current
position.

Leases also expose `lease.critical()`, an async context manager that defers preemption while a
multi-packet operation (such as moving an item between slots) is in flight.

## Built-in actions

| Action | Result | Resources | Notes |
|---|---|---|---|
| `Look(yaw, pitch)` | `None` | LOOK | Sets the look direction. |
| `LookAt(target)` | `None` | LOOK | Block, `Vec3` or `Entity`. |
| `Equip(item, hotbar=0)` | `int` slot | WINDOW | Moves a matching stack into the hotbar if needed. |
| `Eat()` | `str | None` | WINDOW + HANDS | Eats the first hotbar food; `None` when no food. |
| `Dig(pos)` | `bool` | HANDS | Vanilla-ish break delay. |
| `Place(pos, face=UP)` | `bool` | HANDS | Places the held item against a face. |
| `Attack(target=None, reach=3.5)` | `Entity` | HANDS + LOOK | Target by entity, id or nearest. |
| `GoTo(goal)` | `Path` | MOVEMENT + LOOK | Plans and walks; resumable. |

Facade shortcuts live on `bot.actions`: `look`, `look_at`, `goto`, `dig`, `place`, `equip`, `eat`,
`attack`, `stop`, `run` (arbitrary action).

## Goals

A `Goal` answers two questions: is `pos` an end position, and how far is it (heuristically)?

| Goal | Satisfied when |
|---|---|
| `GoalBlock(pos)` | Standing exactly on `pos`. |
| `GoalNear(pos, radius)` | Within `radius` blocks (Euclidean). |
| `GoalXZ(x, z, radius)` | In an X/Z column, ignoring Y. |
| `GoalY(y)` | At height `y`. |
| `GoalGetToBlock(pos)` | On or adjacent to the block (including above/below). |
| `GoalFollow(target, distance)` | Near a target that may move (position or callable). |
| `GoalCompositeAny(*goals)` | Any child satisfied. |
| `GoalCompositeAll(*goals)` | Every child satisfied. |
| `GoalInvert(goal)` | Child not satisfied. |
| `GoalLookAt(pos, distance)` | Near a point for looking at it. |

```python
from pyflayer.pathfinder import GoalNear

handle = bot.actions.goto(GoalNear(BlockPos(100, 64, 100), radius=2))
```

## Planning and execution

```python
from pyflayer.pathfinder import PathPlanner, GoalBlock

planner = PathPlanner(bot.world, bot.world.mc, max_nodes=8000, max_drop=3)
path = await planner.plan(bot.position.floored(), GoalBlock(target))
print(path.complete, path.cost, path.expanded, path.end)
```

- `plan()` takes an immutable snapshot and runs A* in a worker thread (`run_cpu`), so the event loop
  stays responsive.
- `plan_sync()` blocks the current thread; use it only in tools/tests.
- `allow_partial=True` returns a best partial path instead of raising `NoPath`.
- A `Path` is a tuple of feet-block waypoints including the start.

`PathExecutor.follow(path, lease)` walks each waypoint by setting movement/look through the lease
and stops controls on completion. `GoTo` wires planner and executor together and emits
`PathStartedEvent`, `PathUpdatedEvent`, `PathResetEvent` and `GoalReachedEvent`.

## Events from actions

| Event | Fires when |
|---|---|
| `ActionStartedEvent` | An action acquires resources and starts. |
| `ActionFinishedEvent` | Terminal state reached (`done`, `cancelled`, `failed`, …). |
| `ActionPreemptedEvent` | A higher-priority action took over. |
| `PathStartedEvent` | A plan finished and execution begins. |
| `PathUpdatedEvent` | The executor reached a waypoint. |
| `PathResetEvent` | A path was abandoned. |
| `GoalReachedEvent` | The final waypoint was reached. |

## Tuning

| Knob | Where | Effect |
|---|---|---|
| `max_nodes` | `PathPlanner` / `GoTo` | Search budget; higher finds longer paths, costs CPU. |
| `max_drop` | `PathPlanner` | Maximum controlled fall in blocks. |
| `timeout` | `bot.actions.run(..., timeout=)` | Fails the action after this many seconds. |
| `queue` | `run(..., queue=True)` | Waits for resources instead of rejecting with `ActionBusy`. |
| `preempt` | `run(..., preempt=False)` | Refuses to preempt an existing holder. |

## Gotchas

!!! warning "Plan against current chunks"
    A* only sees loaded chunks. Planning to a far coordinate while chunks are still streaming can
    return `NoPath`. Wait for chunks or retry.

!!! warning "Preemption is asynchronous"
    A preempted action's lease is revoked immediately; using `lease.controls` afterwards raises
    `LeaseRevoked`. Check `lease.revoked` in long loops.

## Next steps

- [Actions API](../reference/api/actions.md) — every class and method.
- [Pathfinding API](../reference/api/pathfinding.md) — goals and planner details.
- [Cookbook: walk to a coordinate](../cookbook.md#walk-to-a-coordinate) — a complete recipe.
