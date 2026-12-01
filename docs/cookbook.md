---
description: Copy-paste recipes for common mcflayer tasks, from pinging a server to running a swarm.
---

# Cookbook

## What you'll learn

- A working recipe for each common bot task.
- Which API to reach for and which to avoid.
- The small gotchas that make a recipe fail on a real server.

Every recipe is self-contained. Addresses are placeholders; replace `127.0.0.1` with your server.
All snippets assume Minecraft 1.8.9 and an offline-mode server unless stated otherwise.

## Ping a server

```python
import asyncio
from pyflayer import ping

async def main() -> None:
    status = await ping("play.example.net", protocol="1.8.9")
    print(status.motd())
    print(f"{status.online_players}/{status.max_players}, {status.latency_ms:.0f} ms")

asyncio.run(main())
```

## Connect and disconnect cleanly

```python
import asyncio
from pyflayer import Bot

async def main() -> None:
    bot = Bot("Steve", host="127.0.0.1")
    try:
        await bot.connect()
        ...
    finally:
        await bot.close()

asyncio.run(main())
```

## Wait for spawn before doing anything

```python
from pyflayer.events import SpawnEvent

await bot.connect()
spawn = await bot.wait_for(SpawnEvent, timeout=30)
print("at", spawn.position)
```

## Print chat with the sender

```python
from pyflayer.events import ChatEvent

@bot.event
async def on_chat(event: ChatEvent) -> None:
    msg = event.message
    if msg.sender is None:
        print("[server]", msg.content)        # system/action-bar message
    else:
        print(f"<{msg.sender}> {msg.content}")
```

`ChatMessage.position` distinguishes chat, system and action-bar lines; `is_whisper` is true for
private messages.

## React to a specific chat trigger

```python
from pyflayer.events import ChatEvent

@bot.event
async def on_chat(event: ChatEvent) -> None:
    text = event.message.content.lower()
    if "hello bot" in text:
        await bot.chat("hello human")
```

## Send a command

```python
await bot.send_command("help")               # sends /help
await bot.send_command("/gamemode creative") # already has a slash
```

`send_command` never splits the text. `chat` splits at 256 characters and rate-limits.

## Reply to a whisper

```python
from pyflayer.events import ChatEvent

@bot.event
async def on_chat(event: ChatEvent) -> None:
    msg = event.message
    if msg.is_whisper and msg.sender and "pos" in msg.content.lower():
        pos = bot.position.floored() if bot.position else None
        await bot.chat(f"/msg {msg.sender} {pos}")
```

## Periodic heartbeat (wall time)

```python
from pyflayer.ext import tasks

@tasks.loop(seconds=30)
async def heartbeat() -> None:
    await bot.chat("still here")

heartbeat.start()
...
heartbeat.stop()
```

## Tick-aligned action (20 TPS)

```python
from pyflayer.ext import tasks

@tasks.loop(ticks=20)     # once per second
async def scan() -> None:
    players = [e for e in bot.entities.all() if e.is_player()]
    print(f"{len(players)} players visible")
```

Tick loops only advance while physics is running (spawned, alive, chunk loaded).

## Walk to a coordinate

```python
from pyflayer.models import BlockPos
from pyflayer.errors import NoPath

try:
    path = await bot.actions.goto(BlockPos(100, 64, 100))
    print("arrived via", len(path.points), "waypoints")
except NoPath:
    print("cannot reach that coordinate from here")
```

`goto` accepts a `BlockPos`, a `Vec3`, or any `Goal`.

## Walk near a moving player

```python
from pyflayer.pathfinder import GoalFollow
from pyflayer.models import BlockPos

target_name = "Alex"

def target_pos() -> BlockPos:
    entity = next((e for e in bot.entities.all() if e.name == target_name), None)
    return entity.block_pos if entity else BlockPos(0, 64, 0)

handle = bot.actions.goto(GoalFollow(target_pos, distance=3.0))
...
handle.cancel("done following")
```

A callable target is re-read during execution; a fixed `BlockPos` is not.

## Break a block

```python
from pyflayer.models import BlockPos

pos = bot.find_blocks("diamond_ore", within=16, count=1)
if pos:
    ok = await bot.actions.dig(pos[0])
    print("broke ore" if ok else "dig failed")
```

The `Dig` action applies a vanilla-ish delay and uses the HANDS resource.

## Place a block

```python
from pyflayer.models import BlockPos, Face

target = bot.position.floored().offset(1, 0, 0)
ok = await bot.actions.place(target, face=Face.UP)
print("placed" if ok else "no block placed")
```

Equip the block first if it is not already in the hotbar:

```python
await bot.actions.equip("cobblestone")
```

## Find the nearest ore

```python
ores = bot.find_blocks("diamond_ore", within=32, count=5)
for pos in ores:
    print(pos.to_tuple())
```

`find_blocks` only searches loaded chunks. Wait for chunks to stream if the list is empty.

## Eat when hungry

```python
from pyflayer.events import HealthEvent

@bot.event
async def on_health(event: HealthEvent) -> None:
    if event.food <= 14 and not bot.dead:
        await bot.actions.eat()
```

`bot.survival` already eats at low health when food allows it. This recipe adds a food threshold.

## Equip a weapon and attack

```python
from pyflayer.models import Entity

@bot.event
async def on_entity_spawn(event: object) -> None:
    entity = getattr(event, "entity", None)
    if isinstance(entity, Entity) and entity.name == "Zombie":
        await bot.actions.equip("stone_sword")
        await bot.actions.attack(entity, reach=3.5)
```

Use `attack()` with no argument to hit the nearest entity in reach.

## Command with a prefix

```python
from pyflayer.ext import commands

bot = commands.Bot("Steve", host="127.0.0.1", prefix="!")

@bot.command(brief="Teleport-ish demo")
async def mark(ctx: commands.Context) -> None:
    pos = bot.position.floored() if bot.position else "unknown"
    await ctx.reply(f"mark: {pos}")
```

`!mark` in public chat, or a whisper `mark`, both dispatch.

## Command with typed arguments and a cooldown

```python
from pyflayer.ext import commands

@bot.command()
@commands.cooldown(1, 5.0, commands.BucketType.player)
async def give(ctx: commands.Context, item: str, amount: commands.Range[int, 1, 64] = 1) -> None:
    await ctx.reply(f"giving {amount} x {item}")
```

## A cog with a loop

```python
from pyflayer.ext import commands, tasks

class Watcher(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        super().__init__(bot)
        self.watch.start()

    @commands.command()
    async def chunkcount(self, ctx: commands.Context) -> None:
        await ctx.reply(f"{len(self.bot.world.chunks)} chunks loaded")

    @tasks.loop(seconds=15)
    async def watch(self) -> None:
        if self.bot.health < 10 and not self.bot.dead:
            await self.bot.actions.eat()

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Watcher(bot))
```

## Load an extension

```python
await bot.load_extension("my_plugins.watcher")
await bot.reload_extension("my_plugins.watcher")
await bot.unload_extension("my_plugins.watcher")
```

The module must expose `async def setup(bot)`. `teardown(bot)` is optional. Loading is atomic: a
failure rolls back registrations.

## Stream chat slowly

```python
from pyflayer.events import ChatEvent

async with bot.events.stream(ChatEvent, maxsize=64) as stream:
    async for event in stream:
        await handle_slowly(event.message.content)
        if stream.dropped:
            print("dropped", stream.dropped, "events")
```

The stream drops the oldest event when full rather than blocking the bus.

## Count chunk loads

```python
from pyflayer.events import ChunkLoadEvent

loaded = 0

@bot.event
async def on_chunk_load(event: ChunkLoadEvent) -> None:
    global loaded
    loaded += 1
    if loaded % 100 == 0:
        print(loaded, "chunks, last at", event.pos)
```

## Record entity positions

```python
from pyflayer.events import EntityGoneEvent, EntityMoveEvent

last_seen: dict[int, object] = {}

@bot.event
async def on_entity_move(event: EntityMoveEvent) -> None:
    last_seen[event.entity.entity_id] = event.entity.position

@bot.event
async def on_entity_gone(event: EntityGoneEvent) -> None:
    last_seen.pop(event.entity.entity_id, None)
```

## Respawn after death manually

```python
from pyflayer.events import DeathEvent

bot = Bot("Steve", host="127.0.0.1", auto_respawn=False)

@bot.event
async def on_death(event: DeathEvent) -> None:
    await asyncio.sleep(1)
    await bot.respawn()
```

With `auto_respawn=True` the bot sends the respawn command itself.

## Run a swarm

```python
import asyncio
from pyflayer.swarm import BotCluster, BotSpawnEvent

async def main() -> None:
    cluster = BotCluster("127.0.0.1", tick_groups=2, name_template="Miner{n}")
    cluster.spawn(3)

    @cluster.event
    async def on_bot_spawn(event: BotSpawnEvent) -> None:
        print(event.bot.username, "ready")

    async with cluster:
        await cluster.wait_until_ready(timeout=120)
        await cluster.broadcast("ready")
        print(cluster.metrics_text())

asyncio.run(main())
```

## Test without a server

```python
import asyncio
from pyflayer import Bot
from pyflayer.events import ChatEvent
from pyflayer.testing import FakeServer

async def main() -> None:
    async with FakeServer() as server:
        bot = Bot("Steve", host="127.0.0.1", port=server.port, use_srv=False)
        seen: list[str] = []

        @bot.event
        async def on_chat(event: ChatEvent) -> None:
            seen.append(event.message.content)

        await bot.connect()
        server.announce("hello")
        await asyncio.sleep(0.2)
        assert seen == ["hello"]
        await bot.close()

asyncio.run(main())
```

## Deterministic timing with FakeClock

```python
from pyflayer._internal.clock import FakeClock
from pyflayer import Bot

clock = FakeClock()
bot = Bot("Steve", host="127.0.0.1", clock=clock)
# Event timeouts, chat rate limits and reconnect delays now follow clock.advance().
```

`FakeClock.advance(seconds)` wakes sleepers; `await clock.advance_async(seconds)` also lets awakened
tasks run before returning.

## Keep a bot alive on an idle-kick server

```python
from pyflayer.automation import AntiAFK

afk = AntiAFK(bot, interval=45.0, actions=("look", "jump"))
afk.start()
await bot.run()
```

`AntiAFK` submits idle-priority actions, so it skips a jiggle while mining or combat owns the
controls. Call `await afk.stop()` in cleanup, or use `async with`.

## Answer a welcome or captcha message

```python
from pyflayer.automation import ChatAutomation

chat = ChatAutomation(bot)
chat.start()

@chat.on(r"welcome,? (?P<name>\w+)")
async def welcome(event, match):
    await bot.chat(f"hi {match['name']}")

@chat.on(r"captcha[:\s]+(?P<code>\w+)", once=True)
async def captcha(event, match):
    await bot.chat(match["code"])
```

`once=True` removes the rule after its first match; `cooldown=10.0` rate-limits repeated notices.

## Wait for a specific server message

```python
from pyflayer.automation import ChatAutomation

chat = ChatAutomation(bot)
chat.start()
match = await chat.wait_for_match(r"connected to (?P<server>\w+)", timeout=30.0)
print("joined", match["server"])
```

## Mine nearby ores

```python
from pyflayer.automation import Gatherer

result = await Gatherer(
    bot,
    targets=("coal_ore", "iron_ore", "diamond_ore"),
    radius=32.0,
    max_blocks=32,
).run()
print(result.count, result.stopped)
```

Check `result.skipped` for targets that could not be reached. The gatherer stops on death,
disconnect, the block limit, or when no targets remain.

## Farm nearby mobs

```python
from pyflayer.automation import MobFarmer

result = await MobFarmer(
    bot,
    mobs=("zombie", "skeleton", "spider"),
    radius=16.0,
    max_kills=20,
    requip="iron_sword",
).run()
print(result.kills, result.attacks, result.stopped)
```

Players are ignored unless you pass `allow_players=True`. Add eating or fleeing in a command that
can preempt the farmer.

## Join a proxy server and survive a queue

```python
from pyflayer.automation import LobbyNavigator

nav = LobbyNavigator(
    bot,
    server_command="/server {server}",
    enqueue_command="/queue",
    timeout=90.0,
)
result = await nav.join("skyblock")
if not result.joined:
    print(result.reason, result.messages)
```

`reason` is `"ready"`, `"timeout"` or `"disconnected"`. Chat-based selectors only; a GUI compass
selector needs a custom flow.

## Combine helpers with commands

```python
from pyflayer.automation import Gatherer
from pyflayer.ext import commands

app = commands.Bot("Steve", host="127.0.0.1", prefix="!")

@app.command()
async def mine(ctx: commands.Context) -> None:
    result = await Gatherer(ctx.bot, targets="iron_ore", max_blocks=8).run()
    await ctx.reply(f"mined {result.count}")

@app.command()
async def stop(ctx: commands.Context) -> None:
    ctx.bot.actions.stop()
    await ctx.reply("stopped")
```

## Runnable examples in the repository

Every example below lives in `examples/`, compiles under `python -m compileall examples`, and runs
against a server (or offline tooling) with the documented arguments.

| File | What it shows |
|---|---|
| `examples/ping_server.py` | Server List Ping without logging in. |
| `examples/chat_bot.py` | Minimal connect, spawn and chat handler. |
| `examples/event_logger.py` | Lifecycle events and a greeting on spawn. |
| `examples/world_scan.py` | Waiting for chunks, `find_blocks`, block state lookup. |
| `examples/goto_example.py` | A `GoTo` action with `NoPath` and timeout handling. |
| `examples/physics_demo.py` | Deterministic physics trajectory. |
| `examples/commands_demo.py` | Commands and cogs without a server. |
| `examples/swarm_miners.py` | Cluster setup and per-bot roles. |
| `examples/server_bot.py` | Anti-AFK plus regex chat automation. |
| `examples/gather_demo.py` | Waiting for spawn, then mining with `Gatherer`. |
| `examples/pika_bedwars.py` | A fuller command bot on a public server. |

```bash
python examples/ping_server.py play.example.net
python examples/chat_bot.py 127.0.0.1 25565 Steve
python examples/world_scan.py 127.0.0.1 25565 Steve diamond_ore
```

## Next steps

- [Concepts overview](concepts/index.md) — the model behind these recipes.
- [Event Reference](reference/events/index.md) — every event and payload.
- [FAQ / Troubleshooting](faq.md) — when a recipe fails on a real server.
