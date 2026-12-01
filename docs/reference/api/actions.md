---
description: API reference for the action scheduler, leases, priorities, built-in actions and survival monitor.
---

# Actions API

## What you'll learn

- The scheduler surface and what each method returns.
- `Action`, `Lease`, `ActionHandle` and the built-in action classes.
- Priorities, resources and preemption policies with exact values.

## `ActionScheduler`

`bot.scheduler` / `pyflayer.actions.ActionScheduler`.

| Member | Signature | Summary |
|---|---|---|
| `run` | `(action, *, priority=WORK, preempt=True, queue=False, timeout=None) -> ActionHandle` | Submit and return a handle. |
| `current` | `(resource=None) -> ActionHandle \| None` | Current holder, or holder of one resource. |
| `idle` | property `bool` | Nothing running, queued or suspended. |
| `active` | property `tuple[ActionHandle, ...]` | Running and pending handles. |
| `cancel_all` | `(*, reason="", below=EMERGENCY) -> None` | Cancel work below a priority. |
| `set_barrier` | `(active) -> None` | Stop new actions (death). |
| `release_barrier` | `() -> None` | Allow actions again (respawn). |
| `metrics` | `() -> dict[str, object]` | Diagnostic snapshot. |

**Raises (at submit):** `ActionBusy` when resources conflict and `queue=False` and `preempt=False`.

```python
handle = bot.scheduler.run(my_action, priority=Priority.WORK, timeout=30)
print(bot.scheduler.idle, bot.scheduler.metrics())
```

## `Action` base class

Subclass and implement `async def run(self, lease) -> R`.

| Member | Kind | Summary |
|---|---|---|
| `resources` | class attr `Resource` | Bitmask of required capabilities. |
| `name` | class attr `str` | Name used in events/metrics. |
| `on_preempt` | class attr `OnPreempt` | `ABORT`, `RESUME` or `REQUEUE`. |
| `run` | `async (lease) -> R` | Do the work through `lease`. |
| `on_preempted` | `async (lease, by) -> None` | Fast cleanup (≤ one tick). |
| `checkpoint` | `async () -> object \| None` | State to resume from. |
| `restore` | `async (checkpoint) -> None` | Restore before resuming. |

```python
from pyflayer.actions import Action, Lease, Resource

class Swing(Action[None]):
    resources = Resource.HANDS
    name = "swing"

    async def run(self, lease: Lease) -> None:
        await lease.scheduler.host.swing_arm()
```

## `Lease` and `ControlHandle`

| Member | Summary |
|---|---|
| `lease.priority` | Priority of the owning action. |
| `lease.revoked` | `True` after the lease was taken away. |
| `lease.critical()` | Async context manager deferring preemption. |
| `lease.look(yaw, pitch=0.0)` | Set look through the lease. |
| `lease.jump()` | Request a jump. |
| `lease.child(action, *, resources=None)` | Run a nested action without re-acquiring resources. |
| `lease.controls.set(...)` / `.look(...)` / `.jump()` / `.stop()` | Raw control writes. |

Using controls after revocation raises `LeaseRevoked`.

## `ActionHandle`

Awaitable and cancellable.

| Member | Summary |
|---|---|
| `done` | Final outcome reached. |
| `cancelled` | `cancel()` was called. |
| `wait()` | Await the result. |
| `cancel(reason="")` | Cancel; idempotent. |

Awaiting raises `ActionPreempted`, `ActionCancelled` or `ActionFailed`.

## `Priority` values

| Name | Value |
|---|---|
| `IDLE` | 0 |
| `BACKGROUND` | 10 |
| `WORK` | 20 |
| `USER` | 30 |
| `COMBAT` | 60 |
| `SURVIVAL` | 90 |
| `EMERGENCY` | 100 |

## `Resource` flags

`NONE = 0`, then `MOVEMENT`, `LOOK`, `HANDS`, `WINDOW`, `CHAT` (combinable with `|`).

## `OnPreempt` and `ActionState`

`OnPreempt`: `ABORT`, `RESUME`, `REQUEUE`.

`ActionState`: `PENDING`, `RUNNING`, `SUSPENDED`, `DONE`, `CANCELLED`, `PREEMPTED`, `FAILED`.

## Built-in actions

| Class | Constructor | Result |
|---|---|---|
| `Look` | `(yaw, pitch=0.0)` | `None` |
| `LookAt` | `(target: BlockPos \| Vec3 \| Entity)` | `None` |
| `Equip` | `(item: str \| int, *, hotbar=0)` | `int` slot |
| `Eat` | `()` | `str \| None` (food name) |
| `Dig` | `(pos, ...)` | `bool` |
| `Place` | `(pos, face=Face.UP, ...)` | `bool` |
| `Attack` | `(target=None, *, reach=3.5)` | `Entity` |
| `GoTo` | `(goal, *, planner=None, allow_partial=False, max_nodes=5000)` | `Path` |

See each class in the renderer for the exact keyword-only parameters.

## `ActionFacade`

`bot.actions` is a thin typed front door.

| Method | Default priority | Result |
|---|---|---|
| `run(action, ...)` | caller | `ActionHandle` |
| `look(yaw, pitch=0.0)` | WORK | `ActionHandle[None]` |
| `look_at(target)` | WORK | `ActionHandle[None]` |
| `goto(goal)` | WORK | `ActionHandle[Path]` |
| `dig(pos)` | WORK | `ActionHandle[bool]` |
| `place(pos, *, face=UP)` | WORK | `ActionHandle[bool]` |
| `equip(item, *, hotbar=0)` | WORK | `ActionHandle[int]` |
| `eat()` | SURVIVAL | `ActionHandle[str \| None]` |
| `attack(target=None, *, reach=3.5)` | COMBAT | `ActionHandle[Entity]` |
| `stop()` | — | cancels below EMERGENCY |

## `SurvivalMonitor`

`bot.survival` subscribes to health updates and eats when health is low and food allows it.

| Method | Summary |
|---|---|
| `start()` | Subscribe (idempotent). |
| `stop()` | Unsubscribe. |

## Example

```python
import asyncio
from pyflayer.models import BlockPos

async def mine_one(bot) -> None:
    ores = bot.find_blocks("coal_ore", within=16, count=1)
    if not ores:
        return
    await bot.actions.goto(ores[0])
    await bot.actions.dig(ores[0])

asyncio.create_task(mine_one(bot))
```

## Exhaustive reference

::: pyflayer.actions.base

::: pyflayer.actions.scheduler

::: pyflayer.actions.basic

::: pyflayer.actions.facade

::: pyflayer.actions.survival

## Next steps

- [Pathfinding API](pathfinding.md) — goals, planner, executor.
- [Concepts: pathfinding and actions](../../concepts/pathfinding-actions.md)
- [Action events](../events/actions.md)
