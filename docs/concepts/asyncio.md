---
description: How mcflayer uses asyncio, which calls block, and how to write handlers that do not stall physics.
---

# asyncio and the event loop

## What you'll learn

- Why every mcflayer call is `async` and what that means in practice.
- Which operations are safe inside a handler and which are not.
- How to run blocking work (pathfinding, file I/O, heavy maths) without stalling the 20 TPS loop.
- How tasks, cancellation and `asyncio.run` fit together.

## The one rule

> Never block the event loop. If a call does not return immediately, make it `await` something or
> move it to a worker thread.

A bot is a small real-time system. The physics driver expects to run every 50 ms. A stray
`time.sleep(1)` or a synchronous network call stalls the whole loop: physics stops, keep-alives are
late, and the server eventually disconnects the bot.

## Coroutines versus tasks

A coroutine is a function declared with `async def`. Calling it does nothing until it is awaited or
wrapped in a task.

```python
async def say_hi(bot) -> None:
    await bot.chat("hi")

# Wrong: creates a coroutine and never runs it.
say_hi(bot)

# Right: await it.
await say_hi(bot)

# Also right: schedule it in the background.
task = asyncio.create_task(say_hi(bot))
```

Event handlers may be `async def`. The bus schedules them as tasks automatically, so you do **not**
await a handler yourself. A handler that raises is reported through `ErrorEvent`; it does not crash
the bot.

## A handler is already running on the loop

```python
@bot.event
async def on_chat(event: ChatEvent) -> None:
    # We are on the event loop. Await, never block.
    await asyncio.sleep(0)
    await bot.chat("pong")
```

Inside a handler you may call any `await`-able bot API. Do not call `asyncio.run()` (it cannot nest),
and do not call `loop.run_until_complete()`.

## Blocking work belongs in a thread

Pathfinding already plans off-loop via `run_cpu`. For your own code, use
`asyncio.to_thread` (standard library) or the library helper `pyflayer._internal.cpu.run_cpu`:

```python
import asyncio
import json

@bot.event
async def on_chat(event: ChatEvent) -> None:
    payload = await asyncio.to_thread(json.dumps, {"message": event.message.content})
    print(len(payload))
```

!!! warning "Thread safety"
    Do not mutate `bot.world`, call `bot.set_movement()`, or dispatch events from a worker thread.
    Threads are for pure computation and I/O that returns data; all bot mutation happens back on the
    loop after the `await`.

## Timeouts and cancellation

Wrap anything that can hang:

```python
try:
    spawn = await bot.wait_for(SpawnEvent, timeout=30)
except TimeoutError:
    print("server never spawned us")
```

`wait_for(..., timeout=)` uses the bot's injected clock. `asyncio.wait_for` is fine too but uses
wall time. Cancelling a task raises `asyncio.CancelledError` inside it; let it propagate unless you
have cleanup to do.

```python
task = asyncio.create_task(bot.run())
await asyncio.sleep(10)
task.cancel()
try:
    await task
except asyncio.CancelledError:
    pass
await bot.close()
```

## Structured concurrency

Prefer `asyncio.TaskGroup` (3.11+) for a fixed set of cooperating tasks:

```python
async def main() -> None:
    bot = Bot("Steve", host="127.0.0.1")
    await bot.connect()
    async with asyncio.TaskGroup() as group:
        group.create_task(bot.run())
        group.create_task(my_supervisor(bot))
```

When one task fails, the group cancels the others. Always close the bot in a `finally` or with
`async with bot:`.

## The bot as an async context manager

```python
async with Bot("Steve", host="127.0.0.1") as bot:
    await bot.wait_for(SpawnEvent)
    await bot.chat("hi")
# close() ran automatically
```

`Bot.__aenter__` calls `connect()`; `__aexit__` calls `close()`.

## What runs in the background

| Background task | Started by | Stopped by |
|---|---|---|
| Packet reader | `bot.run()` (you own it) | connection close / task cancellation |
| Physics driver | first spawn position packet | `bot.close()` / disconnect |
| Command chat listener | `commands.Bot.__init__` | `close()` |
| Cog loops | `cog_load` or `loop.start()` | `remove_cog`, `close()`, loop error |

`bot.close()` cancels the scheduler, stops the survival monitor and physics, and closes the client.
It is idempotent.

## Common asyncio mistakes

| Symptom | Cause | Fix |
|---|---|---|
| `RuntimeWarning: coroutine ... was never awaited` | Forgot `await`. | `await bot.connect()`, `await bot.chat(...)`. |
| Bot freezes then disconnects | Blocking call on the loop. | `asyncio.sleep`, `asyncio.to_thread`. |
| `RuntimeError: asyncio.run() cannot be called from a running event loop` | Nested `asyncio.run`. | `await main()` from an existing loop. |
| Handler silently does nothing | Registered a sync function that was never awaited? No: sync handlers run inline. Check the name maps to an event. | Use `@bot.event`; unknown names raise `ValueError`. |
| Tasks linger after shutdown | You created tasks and never cancelled them. | Track tasks, cancel in `finally`, or use a `TaskGroup`. |

## Next steps

- [Connections and lifecycle](connection.md) — connect, run, close, reconnect.
- [Events](events.md) — handler semantics and error reporting.
- [Physics](physics.md) — what the 20 TPS loop is doing.
