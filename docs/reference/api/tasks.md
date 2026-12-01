---
description: API reference for tasks.loop: intervals, hooks, lifecycle and standalone loops.
---

# Tasks API

## What you'll learn

- The exact `tasks.loop` signature and validation rules.
- The `Loop` descriptor and the bound-loop runtime.
- Which methods exist on a cog-bound loop and a standalone loop.

## `tasks.loop`

```python
loop(
    *,
    seconds=MISSING,
    minutes=MISSING,
    hours=MISSING,
    ticks=None,
    time=MISSING,
    count=None,
    reconnect=True,
    name=None,
)
```

Returns a decorator that requires an `async def`. Supplying more than one wall-time unit raises
`TypeError`; a non-coroutine raises `TypeError`.

| Parameter | Type | Description |
|---|---|---|
| `seconds` / `minutes` / `hours` | `float` | Wall-clock interval; at most one. |
| `ticks` | `int \| None` | Run once per N physics ticks. |
| `time` | alias | Accepted for discord.py familiarity but **not scheduled**; use another unit. |
| `count` | `int \| None` | Stop after N iterations. |
| `reconnect` | `bool` | Pause while disconnected (default `True`). |
| `name` | `str \| None` | Log name. |

```python
from pyflayer.ext import tasks

@tasks.loop(seconds=10)
async def heartbeat() -> None:
    ...

@tasks.loop(ticks=20, count=5)
async def five_seconds() -> None:
    ...
```

## `Loop` descriptor

| Member | Summary |
|---|---|
| `before_loop(coro)` | Hook before the first iteration. |
| `after_loop(coro)` | Hook after the loop stops. |
| `error(coro)` | Exception handler. |
| `start(*args, **kwargs) -> asyncio.Task` | Start a standalone loop. |
| `stop()` | Stop after the current iteration. |
| `cancel()` | Cancel immediately. |
| `restart(*args, **kwargs)` | Cancel and start again. |
| `change_interval(**kwargs)` | Update a standalone interval. |
| `is_running()` | Task is live. |
| `failed()` | A standalone loop stopped on an error. |
| `is_being_cancelled()` | Cancellation in progress. |
| `current_loop` | Completed iterations. |

Inside a `Cog`, accessing the descriptor returns a per-instance bound loop with the same lifecycle
methods plus `bot` (resolved from the cog). `remove_cog` cancels the cog's loops.

```python
class Poller(commands.Cog):
    @tasks.loop(seconds=5)
    async def poll(self) -> None:
        ...

    def __init__(self, bot):
        super().__init__(bot)
        self.poll.start()

    @poll.error
    async def poll_error(self, error: BaseException) -> None:
        print("poll failed", error)
```

## Runtime properties

A bound loop exposes `name`, `current_loop`, `bot`, `is_running()`, `failed()`,
`is_being_cancelled()`, and `start`/`stop`/`cancel`/`restart`/`change_interval`.

## Errors

- `TypeError` at declaration for a sync function or multiple time units.
- `RuntimeError` when `start()` is called while the loop is already running.
- Iteration exceptions go to the `.error` handler, or are logged and stop the loop.

## Exhaustive reference

::: pyflayer.ext.tasks.loop

## Next steps

- [Concepts: tasks and loops](../../concepts/tasks.md)
- [Commands API](commands.md) — cogs that own loops.
- [Cookbook](../../cookbook.md) — periodic and tick-aligned recipes.
