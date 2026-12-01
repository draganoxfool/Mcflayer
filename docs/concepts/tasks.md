---
description: Recurring coroutines with tasks.loop, aligned to wall time or 20 TPS physics ticks.
---

# Tasks and loops

## What you'll learn

- How to run a coroutine every N seconds or every N physics ticks.
- How to start, stop, restart and inspect a loop.
- How loops behave when the connection drops.
- How to handle errors and cleanup.

## Wall time versus ticks

```python
from pyflayer.ext import tasks

@tasks.loop(seconds=10)
async def heartbeat() -> None:
    ...

@tasks.loop(ticks=20)          # once per second at 20 TPS
async def look_around() -> None:
    ...
```

| Argument | Meaning |
|---|---|
| `seconds=`, `minutes=`, `hours=` | Wall-clock interval. At most one may be given. |
| `ticks=` | Run once per N `PhysicsTickEvent`s (Minecraft-native). |
| `count=` | Stop after N iterations; `None` runs forever. |
| `reconnect=` | Pause while disconnected and resume after reconnect (default `True`). |
| `name=` | Log name. |

Supplying more than one wall-time unit raises `TypeError`. `tasks.loop` requires an `async def`; a
sync function raises `TypeError` at declaration time.

## Using a loop in a cog

A loop is a descriptor. Inside a `Cog`, it binds to the cog instance and uses `cog.bot` for the
clock and physics ticks.

```python
from pyflayer.ext import commands, tasks

class Farmer(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        super().__init__(bot)
        self.harvest.start()

    @tasks.loop(seconds=5)
    async def harvest(self) -> None:
        crops = self.bot.find_blocks("wheat", within=8, count=4)
        for crop in crops:
            await self.bot.actions.dig(crop)

    @harvest.before_loop
    async def before(self) -> None:
        await self.bot.wait_until_ready()

    @harvest.after_loop
    async def after(self) -> None:
        if not self.harvest.is_being_cancelled():
            await self.bot.chat("harvest loop ended")

    @harvest.error
    async def on_error(self, error: BaseException) -> None:
        await self.bot.chat(f"harvest error: {error}")

await bot.add_cog(Farmer(bot))
```

`remove_cog` cancels the cog's loops after letting the current iteration finish where possible.

## Standalone loops

Outside a cog the descriptor is still usable:

```python
@tasks.loop(seconds=30)
async def status() -> None:
    print("still alive")

task = status.start()
status.change_interval(seconds=60)
status.stop()          # after the current iteration
# or
status.cancel()        # immediately
status.restart()
print(status.is_running(), status.current_loop, status.failed())
```

`start()` returns the backing `asyncio.Task`. Calling `start()` twice while running raises
`RuntimeError`.

## Hooks

| Hook | Runs |
|---|---|
| `@loop.before_loop` | Once before the first iteration. |
| `@loop.after_loop` | Once after the loop stops, including cancellation. |
| `@loop.error` | When an iteration raises; receives the exception. |

A loop with an `error` handler keeps running unless the handler cancels it. Without a handler, the
exception is logged and the loop stops; `failed()` reports `True` for a standalone loop.

## Reconnect behaviour

With `reconnect=True`, a loop pauses while the bot is disconnected and resumes when the connection
returns. This avoids a pile of failures during a reconnect. Set `reconnect=False` if the loop should
stop permanently on disconnect.

## Timing guarantees

- Wall-time loops use the bot's injected `Clock`, so `FakeClock` can drive them in tests.
- Tick loops count **completed** `PhysicsTickEvent`s. If physics is paused (not spawned, dead,
  unloaded chunk), ticks do not advance and the loop does not run.
- Intervals are minimum spacing; a slow iteration delays the next one rather than overlapping.

## Gotchas

| Symptom | Cause | Fix |
|---|---|---|
| Loop never runs | Not started; tick loop waiting for spawn. | Call `start()` or start it in `cog_load`. |
| `TypeError` at class definition | Function is not `async def`. | Make the loop body async. |
| Loop dies silently | No `.error` handler. | Add one and log. |
| Duplicate work | `start()` called in both `__init__` and `cog_load`. | Start in exactly one place. |
| Loop keeps running after removal | Started as a standalone loop, not cog-owned. | Stop it yourself or use a cog. |

## Next steps

- [Tasks API](../reference/api/tasks.md) — `Loop` and `loop` signatures.
- [Commands, cogs and extensions](commands.md) — where loops usually live.
- [Cookbook](../cookbook.md) — periodic and tick-aligned recipes.
