---
description: mcflayer is an asyncio Python library for building Minecraft Java Edition bots.
---

# mcflayer

mcflayer is an asyncio library for writing Minecraft Java Edition bots in Python. It speaks the
Minecraft protocol directly, keeps a live copy of the world, simulates player physics, walks paths,
runs scheduled actions, handles chat commands, and can coordinate many bots on one server.

The documented reference target is **Minecraft Java Edition 1.8.9 (protocol 47)**. 1.12.2, 1.20.4
and 26.1 are also wired and covered by the in-process harness, but they do not yet have a live-server
or anti-cheat guarantee. See the [support matrix](versions/support-matrix.md).

!!! note "Two names"
    The PyPI distribution is **`mcflayer`**. The import package is **`pyflayer`**, so all Python
    examples begin with `import pyflayer` or `from pyflayer import Bot`.

## What you'll learn

- What mcflayer can do and what it deliberately does not do.
- Where to go first if you are new to bots or new to asyncio.
- How the major parts fit together.

## What it looks like

```python
import asyncio

from pyflayer import Bot
from pyflayer.events import ChatEvent, SpawnEvent


async def main() -> None:
    bot = Bot("Steve", host="play.example.net", version="1.8.9")

    @bot.event
    async def on_spawn(event: SpawnEvent) -> None:
        print("spawned at", event.position)

    @bot.event
    async def on_chat(event: ChatEvent) -> None:
        print(f"<{event.message.sender}> {event.message.content}")

    await bot.connect()   # returns after Join Game
    await bot.run()       # reads packets until the connection ends


asyncio.run(main())
```

That program is the whole shape of a bot: **connect**, register **event handlers**, then **run**.
Everything else in this documentation elaborates on those three steps.

## The pieces

| Layer | What it does | Start here |
|---|---|---|
| `Bot` | Owns one connection, the world, physics, inventory, actions and events. | [Bot API](reference/api/bot.md) |
| Events | Typed dataclasses delivered to `on_<name>` handlers, waiters and streams. | [Events](concepts/events.md) |
| World | Decodes 1.8 chunks, tracks blocks, entities, block updates and raycasts. | [World state](concepts/world.md) |
| Physics | Deterministic 20 TPS player simulation and movement packets. | [Physics](concepts/physics.md) |
| Actions & pathfinding | One scheduler resolves conflicts; A* plans routes. | [Pathfinding and actions](concepts/pathfinding-actions.md) |
| Commands | discord.py-inspired commands, cogs, checks and extensions (not a port). | [Commands](concepts/commands.md) |
| Tasks | `tasks.loop` on wall time or physics ticks. | [Tasks](concepts/tasks.md) |
| Swarm | Many bots sharing chunks, tick drivers, claims and metrics. | [Swarms](concepts/swarm.md) |

```mermaid
flowchart LR
    Socket[TCP socket] --> Protocol[Protocol client]
    Protocol --> Bot[Bot]
    Bot --> World[World state]
    Bot --> Physics[Physics + tick driver]
    Bot --> Events[Event bus]
    Events --> You[Your handlers]
    Bot --> Actions[Action scheduler]
    Actions --> Paths[A* pathfinder]
    Actions --> Physics
    Bot --> Commands[Commands / cogs]
    Swarm[BotCluster] --> Bots[Many Bot instances]
    Bots --> Socket
```

## Install in one line

```bash
pip install mcflayer
```

Full options, including a virtual environment and the documentation dependencies, are on the
[Installation](installation.md) page.

## Honest status

- **Verified:** the library's unit test suite, 1.8.9 protocol encode/decode, world decoding,
  physics, pathfinding, actions, commands, and cluster internals.
- **Environment-dependent:** a live soak against a vanilla/Paper server with anti-cheat enabled,
  and a long multi-bot soak. These are validation gates, not shipped guarantees. See
  [Roadmap](roadmap.md).
- **Tier 2, not live-verified:** 1.12.2, 1.20.4 and 26.1. They are supported targets for basic
  login/play, but real-server and anti-cheat validation is still open.
- **Not supported:** Bedrock, pre-1.7 protocols, snapshots, and discord.py features such as
  interactions, slash commands, views and guild permissions.

## Next steps

- New to the library? Read the [Quickstart](quickstart.md).
- New to asyncio? Read [asyncio and the event loop](concepts/asyncio.md) first.
- Looking for a task? Browse the [Cookbook](cookbook.md).
- Need a signature? Use the [API Reference](reference/api/index.md).
