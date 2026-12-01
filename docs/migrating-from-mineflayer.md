---
description: A concept-by-concept mapping from mineflayer (JavaScript) to mcflayer (Python asyncio).
---

# Migrating from mineflayer

## What you'll learn

- How mineflayer concepts map to mcflayer names.
- Where the models differ (events, actions, physics, swarms).
- What mineflayer features have no direct equivalent here.

## The big picture

mineflayer is callback/EventEmitter-based JavaScript. mcflayer is `asyncio` Python with typed
dataclasses for events.

| mineflayer | mcflayer |
|---|---|
| `createBot({...})` | `Bot("Name", host=...)` |
| `bot.on('chat', ...)` | `@bot.event async def on_chat(event)` |
| `bot.once('spawn', ...)` | `await bot.wait_for(SpawnEvent)` |
| `bot.chat('hi')` | `await bot.chat("hi")` |
| `bot.end()` | `await bot.close()` |
| `bot.quit()` | `await bot.close()` |
| `bot.pathfinder.goto(goal)` | `await bot.actions.goto(goal)` |
| `bot.dig(block)` | `await bot.actions.dig(pos)` |
| `bot.placeBlock(block, vec)` | `await bot.actions.place(pos, face=...)` |
| `bot.equip(item, dest)` | `await bot.actions.equip(item, hotbar=0)` |
| `bot.attack(entity)` | `await bot.actions.attack(entity)` |
| `bot.setControlState('forward', true)` | `bot.set_movement(forward=1.0)` |
| `bot.look(yaw, pitch)` | `bot.look(yaw=..., pitch=...)` |
| `bot.nearestEntity()` | `bot.entities` iteration (no helper) |
| `bot.blockAt(vec)` | `bot.world.block_at(pos)` |
| `bot.findBlock({matching})` | `bot.find_blocks(name, within=...)` |
| `mineflayer.tasks.loop` | `pyflayer.ext.tasks.loop` |
| `bot.loadPlugin(plugin)` | `await bot.load_extension("module")` |
| `bot.registry` / `minecraft-data` | `bot.mc` / `McData.load(version)` |

## Creating a bot

mineflayer:

```js
const mineflayer = require('mineflayer')
const bot = mineflayer.createBot({ host: 'localhost', username: 'Steve' })
bot.on('spawn', () => console.log('spawned'))
```

mcflayer:

```python
from pyflayer import Bot
from pyflayer.events import SpawnEvent

bot = Bot("Steve", host="localhost")

@bot.event
async def on_spawn(event: SpawnEvent) -> None:
    print("spawned")

await bot.connect()
await bot.run()
```

`connect()` is a distinct step. It logs in and returns `JoinEvent`; `run()` reads packets. mineflayer
does both implicitly.

## Events

mineflayer uses string names and loose arguments. mcflayer uses one typed event object per event, and
the handler name is derived from the class (`ChatEvent` → `on_chat`).

```python
@bot.event
async def on_chat(event: ChatEvent) -> None:
    print(event.message.sender, event.message.content)
```

See the [Event Reference](reference/events/index.md) for every event and payload.

## Chat

`bot.chat()` is `await bot.chat()` here and applies 1.8 rate limiting and 256-character splitting.
For commands use `await bot.send_command("help")` rather than embedding a slash yourself.

## Pathfinding

mineflayer's `mineflayer-pathfinder` exposes goals like `GoalBlock`, `GoalNear`, `GoalFollow`.
mcflayer has the same goal names under `pyflayer.pathfinder`, driven by `bot.actions.goto(goal)`.

| mineflayer-pathfinder | mcflayer |
|---|---|
| `new GoalBlock(x, y, z)` | `GoalBlock(BlockPos(x, y, z))` |
| `new GoalNear(x, y, z, r)` | `GoalNear(BlockPos(x, y, z), r)` |
| `new GoalFollow(entity, r)` | `GoalFollow(callable, r)` |
| `new GoalInvert(goal)` | `GoalInvert(goal)` |
| `new GoalCompositeAny([...])` | `GoalCompositeAny((...))` |

The pathfinder runs A* off the event loop against an immutable snapshot, so results reflect the
world at planning time.

## Physics and controls

mineflayer exposes `setControlState` and `look`. mcflayer exposes `set_movement` and `look`, but you
should usually go through `bot.actions`, which arbitrates a single writer. Direct control writes
while an action runs will fight it.

```python
bot.set_movement(forward=1.0, sprint=True)
bot.look(yaw=90.0)
bot.stop_movement()
```

## World and blocks

mineflayer block objects carry methods; mcflayer gives you positions and a world API.

```python
from pyflayer.models import BlockPos

state = bot.world.block_at(BlockPos(0, 64, 0))
print(state.name, state.metadata)

for pos in bot.find_blocks("diamond_ore", within=16, count=5):
    print(pos)
```

There is no `block.update()` or live block object; re-query the world.

## Plugins versus extensions

mineflayer plugins are functions that mutate the bot. mcflayer extensions are modules with
`async def setup(bot)` / `teardown(bot)`, loaded atomically:

```python
await bot.load_extension("my_plugins.greeter")
await bot.reload_extension("my_plugins.greeter")
```

For grouped behaviour, use `commands.Cog` rather than ad-hoc monkeypatching.

## Swarms

mineflayer has no first-class swarm. mcflayer's `BotCluster` adds shared chunk storage, tick groups,
login staggering, claims, a blackboard and metrics. If you ran many mineflayer bots with your own
supervisor, that logic maps to `BotCluster`.

## What has no equivalent

- `bot.inventory` item classes with methods: items are immutable `ItemStack` values.
- `prismarine-viewer` / rendering: out of scope.
- Sign editing, book writing, villager trading UIs: not implemented.
- Arbitrary modern-version support: the verified target is 1.8.9.

## Behaviour differences to expect

| Area | mineflayer | mcflayer |
|---|---|---|
| Concurrency | EventEmitter callbacks | Awaitable handlers, scheduled as tasks |
| Errors | Often logged | Typed `PyFlayerError` subclasses |
| Time | Real time | Injected `Clock`, testable with `FakeClock` |
| Version | Many versions | 1.8.9 verified |
| Commands | External plugins | Built-in `ext.commands` |

## Next steps

- [Quickstart](quickstart.md) — the Python-first path.
- [Concepts: events](concepts/events.md) — typed delivery model.
- [Cookbook](cookbook.md) — recipes for common tasks.
