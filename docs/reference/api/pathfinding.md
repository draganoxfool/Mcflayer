---
description: API reference for goals, A* search, the planner, paths, the executor and path events.
---

# Pathfinding API

## What you'll learn

- Every goal type and its constructor.
- The planner, search result and path objects.
- How the executor drives movement and which events it emits.

## Goals

A goal implements `is_end(pos) -> bool` and `heuristic(pos) -> float`.

| Goal | Constructor | Satisfied when |
|---|---|---|
| `GoalBlock` | `(pos: BlockPos)` | Exactly on `pos`. |
| `GoalNear` | `(pos: BlockPos, radius: float)` | Within `radius` (Euclidean). |
| `GoalXZ` | `(x: int, z: int, radius: float)` | X/Z within radius, any Y. |
| `GoalY` | `(y: int)` | At height `y`. |
| `GoalGetToBlock` | `(pos: BlockPos)` | On or adjacent to the block. |
| `GoalFollow` | `(target: BlockPos \| Callable[[], BlockPos], distance: float)` | Near a possibly moving target. |
| `GoalCompositeAny` | `(goals: tuple[Goal, ...])` | Any child satisfied. |
| `GoalCompositeAll` | `(goals: tuple[Goal, ...])` | Every child satisfied. |
| `GoalInvert` | `(goal: Goal)` | Child not satisfied. |
| `GoalLookAt` | `(pos: BlockPos, distance: float)` | Near a point for looking. |

```python
from pyflayer.models import BlockPos
from pyflayer.pathfinder import GoalNear, GoalCompositeAny, GoalXZ

goal = GoalCompositeAny((GoalNear(BlockPos(10, 64, 10), 2.0), GoalXZ(30, 30, 1.0)))
```

**Notes:** `GoalFollow` accepts a callable so the target can move during execution. Composite goals
propagate `is_end` and combine heuristics.

## `Path` and `PathSearchResult`

| Type | Fields | Meaning |
|---|---|---|
| `Path` | `points`, `complete`, `cost`, `expanded` | Feet-block waypoints including start. |
| `PathSearchResult` | `path`, `complete`, `cost`, `expanded` | Raw search outcome. |

Both expose `.end` (last waypoint or `None`) and `Path` supports `len(path)`.

```python
path = await bot.actions.goto(target)
print(path.complete, path.cost, path.expanded, path.end, len(path))
```

## `PathPlanner`

```python
PathPlanner(
    world,
    mc,
    *,
    max_nodes=5000,
    max_drop=3,
    cache=None,
    world_key=None,
)
```

| Method | Summary |
|---|---|
| `plan_sync(start, goal, *, allow_partial=False)` | Plan on the calling thread. |
| `plan(start, goal, *, allow_partial=False)` | Snapshot and plan off-loop via `run_cpu`. |

**Returns:** `Path`.
**Raises:** `NoPath` when incomplete and `allow_partial=False`; `PathTimeout` if the budget is
exhausted in a way the search reports as a timeout.

**Notes:** `start` accepts a `BlockPos` or `Vec3` (floored). `cache` must provide `make_key`, `get`
and `put`; `swarm.PathCache` satisfies it.

```python
from pyflayer.pathfinder import PathPlanner, GoalBlock

planner = PathPlanner(bot.world, bot.world.mc, max_nodes=8000, max_drop=3)
path = await planner.plan(bot.position.floored(), GoalBlock(target))
```

## `PathExecutor`

`PathExecutor(host).follow(path, lease)` walks `path.points[1:]`, setting controls through the
lease's `ControlHandle`. It dispatches `PathUpdatedEvent` per waypoint and `GoalReachedEvent` at the
end, and `PathResetEvent` when a step raises. Controls are stopped in a `finally` block.

The host must provide `position`, `events` and `look(...)`.

## `search` and `BlockClassifier`

`search(world, mc, start, goal, *, max_nodes=5000, max_drop=3)` is the synchronous A* core. It uses
a `WorldView` protocol (`block_state_id`, `is_loaded`, `min_y`, `height`). `BlockClassifier` caches
collision/hazard/climbable flags per state id.

Use `search` in tools and tests; in a bot, use `PathPlanner.plan()` so the work leaves the loop.

## Cost constants

| Constant | Meaning |
|---|---|
| `COST_TRAVERSE` | Flat walking. |
| `COST_DIAGONAL` | Diagonal step surcharge. |
| `COST_ASCEND` | Step up. |
| `COST_CLIMB` | Climbing. |

## Path events

`PathStartedEvent` (from `GoTo`), `PathUpdatedEvent`, `PathResetEvent`, `GoalReachedEvent` (from the
executor). Payloads are in the [actions event reference](../events/actions.md).

## Gotchas

!!! warning "Loaded chunks only"
    A* cannot see unloaded chunks. A far goal may raise `NoPath` until chunks stream in.

!!! warning "`allow_partial` changes the contract"
    With `allow_partial=True`, a `Path` with `complete=False` is returned instead of `NoPath`. Check
    `path.complete` before treating arrival as success.

## Exhaustive reference

::: pyflayer.pathfinder.goals

::: pyflayer.pathfinder.planner

::: pyflayer.pathfinder.astar

::: pyflayer.pathfinder.executor

## Next steps

- [Actions API](actions.md) — how `GoTo` combines planner and executor.
- [World API](world.md) — snapshots and block queries.
- [Concepts: pathfinding and actions](../../concepts/pathfinding-actions.md)
