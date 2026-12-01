---
description: Complete API reference index grouped by area, with every public module mapped to a page.
---

# API Reference

## What you'll learn

- Which page documents each part of the library.
- The convention every entry follows.
- Where to look first for a given task.

## How these pages are built

Each page starts with hand-written explanations, tables and examples. The bottom of every page
includes an **exhaustive reference** rendered from the source docstrings, so the page stays correct
as signatures evolve. The source in `src/pyflayer/` is authoritative; if a table and the renderer
disagree, the renderer wins and the table is a bug to report.

Every function and method entry covers: summary, when to use it, parameters, returns, raises,
notes/gotchas, an example, and see-also links. Attributes include their type, whether they are
read-only, a description and how fresh the value is.

## Pages

| Page | Covers |
|---|---|
| [Bot](bot.md) | `Bot`, `BotState`, `PlayerInfo`, chat helpers. |
| [Events](events.md) | `EventBus`, `Subscription`, `Expectation`, `Event`, catalog. |
| [Actions](actions.md) | Scheduler, leases, built-in actions, facade, survival. |
| [Pathfinding](pathfinding.md) | Goals, planner, A*, executor, path events. |
| [World](world.md) | Chunks, sections, palettes, blocks, entities, raycast, snapshots, shared stores. |
| [Physics](physics.md) | Constants, state, controls, engine, collision, tick driver. |
| [Commands](commands.md) | `commands.Bot`, commands, cogs, converters, checks, flags, help, errors. |
| [Tasks](tasks.md) | `tasks.loop` and the `Loop` runtime. |
| [Swarm](swarm.md) | `BotCluster`, shared worlds, staggering, claims, blackboard, metrics. |
| [Models](models.md) | Vectors, positions, `AABB`, enums, items, chat components. |
| [Data and versions](data.md) | `McData`, registries, features, versions, shapes, schemas. |
| [Protocol and auth](protocol.md) | Client, connection, framing, buffers, registry, auth, status. |
| [Errors](errors.md) | Every exception and its fields. |
| [Testing and CLI](testing-cli.md) | `FakeServer`, `FakeClock`, `pyflayer-connect`. |

## Top-level package

Most code only needs these imports:

```python
from pyflayer import Bot, McData, Features, ping
from pyflayer.models import BlockPos, Vec3, Face, ItemStack, ChatMessage
from pyflayer.events import ChatEvent, SpawnEvent, Event
from pyflayer.errors import PyFlayerError, NoPath
from pyflayer.ext import commands, tasks
from pyflayer.swarm import BotCluster
```

The package root re-exports the stable surface. Deeper modules (`pyflayer.world`, `pyflayer.physics`,
`pyflayer.protocol`) are public too and are documented on their own pages.

## Map by task

| I want to… | Read |
|---|---|
| Connect and log in | [Bot](bot.md), [Connection concept](../../concepts/connection.md) |
| React to chat | [Events](events.md), [Chat events](../events/chat.md) |
| Move or break blocks | [Actions](actions.md), [Pathfinding](pathfinding.md) |
| Read the world | [World](world.md), [World concept](../../concepts/world.md) |
| Build a chat command bot | [Commands](commands.md), [Commands concept](../../concepts/commands.md) |
| Run something periodically | [Tasks](tasks.md) |
| Run many bots | [Swarm](swarm.md), [Swarm concept](../../concepts/swarm.md) |
| Debug the wire | [Protocol and auth](protocol.md) |
| Write tests | [Testing and CLI](testing-cli.md) |

## Gotchas

!!! warning "The renderer is the source of truth"
    If a signature differs from a hand-written table, the source docstring renderer is correct.

!!! warning "Keyword-only parameters"
    Many constructors and methods use `*` to force keyword arguments. Read `show_signature` output
    before copying a call.

## Next steps

- [Event Reference](../events/index.md) — payloads for every event.
- [Concepts overview](../../concepts/index.md) — the mental model.
- [Glossary](../../glossary.md) — terminology used across these pages.
