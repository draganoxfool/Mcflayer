---
description: Definitions for the terms used across mcflayer documentation.
---

# Glossary

## What you'll learn

- The precise meaning of each term as used in these docs.
- Which terms are protocol-level versus library-level.

## Core terms

| Term | Meaning |
|---|---|
| **bot** | One connected player, represented by `pyflayer.Bot`. Owns a client, world, physics and scheduler. |
| **cluster** | Many bots supervised together by `pyflayer.swarm.BotCluster`. |
| **client** | The protocol connection object (`ProtocolClient`). One per connection attempt. |
| **join** | The server accepted the login and sent Join Game. `connect()` returns here. |
| **spawn** | The first server position packet arrived; the bot now has a position. `SpawnEvent`. |
| **tick** | One 50 ms physics step at 20 TPS. |
| **TPS** | Ticks per second; 20 in vanilla Minecraft. |
| **event** | An immutable dataclass delivered by the `EventBus` (for example `ChatEvent`). |
| **handler** | An async function registered for an event; its name encodes the event (`on_chat`). |
| **listener** | A handler function or, on a cog, a method marked with `@Cog.listener()`. |
| **subscription** | The handle returned by `EventBus.subscribe`, used to unsubscribe. |
| **waiter** | A `wait_for`/`expect` registration that resolves with the next matching event. |
| **action** | A unit of behaviour scheduled through the `ActionScheduler`. |
| **lease** | The capability token an action holds to write controls. |
| **preemption** | A higher-priority action taking a lease from a lower-priority one. |
| **priority** | A `Priority` enum value ordering actions; higher wins. |
| **resource** | A `Resource` flag naming a control surface (movement, look, hands, window, chat). |
| **goal** | A pathfinding success condition (`GoalBlock`, `GoalNear`, …). |
| **path** | An ordered tuple of feet-block waypoints from start to goal. |
| **planner** | The A* search component (`PathPlanner`). |
| **executor** | The component that walks a path through a lease (`PathExecutor`). |
| **snapshot** | An immutable copy of world state safe to read off the event loop. |
| **dimension** | A world id (0 overworld, -1 nether, 1 end in 1.8). |
| **chunk / column** | A 16×256×16 world column. |
| **section** | A 16×16×16 slice of a chunk column. |
| **block state id** | In 1.8, `(block_id << 4) \| metadata`. |
| **palette** | The block storage format; 1.8 uses a direct `uint16` array. |
| **entity** | A tracked non-player or player entity. |
| **raycast** | A DDA march that returns the first block hit along a ray. |
| **cog** | A class grouping commands, listeners and loops. |
| **command** | A chat-triggered handler with typed arguments. |
| **group** | A command that contains subcommands. |
| **converter** | A function that turns an argument string into a typed value. |
| **check** | A predicate that must pass before a command runs. |
| **cooldown** | A rate limit on command invocations. |
| **flag** | A `--name value` keyword option parsed by `FlagConverter`. |
| **extension** | A module with `setup(bot)`/`teardown(bot)`, loaded atomically. |
| **loop** | A recurring coroutine from `tasks.loop`. |
| **stagger** | Spacing bot logins to avoid server throttling (`LoginStaggerPolicy`). |
| **tick group** | A subset of cluster bots sharing one `TickDriver`. |
| **claim** | An advisory reservation of a block or region in a cluster. |
| **blackboard** | A shared key/value store for cluster coordination. |
| **shared world** | A refcounted chunk store that several bots read through views. |

## Protocol terms

| Term | Meaning |
|---|---|
| **protocol** | The wire version number; 47 for 1.8.9. |
| **VarInt** | Variable-length integer encoding used throughout the protocol. |
| **handshake** | The first packet, selecting the next state and protocol. |
| **framing** | Length-prefixed packet framing, optionally compressed. |
| **compression** | zlib framing after the server sets a threshold. |
| **encryption** | AES-128-CFB8 after an RSA key exchange. |
| **SRV record** | DNS record redirecting a hostname to a host/port. |
| **SLP** | Server List Ping; the status request behind `ping()`. |
| **MOTD** | The status message of the day. |
| **NBT** | Named Binary Tag, Minecraft's structured data format. |
| **position packing** | Packing x/y/z into a single 64-bit value. |
| **keep-alive** | Periodic client/server liveness exchange. |
| **teleport confirm** | Acknowledging a server position; echo in 1.8, id in 1.9+. |

## Terms specific to this project

| Term | Meaning |
|---|---|
| **reference target** | Minecraft 1.8.9 / protocol 47, the only verified behaviour. |
| **vendored data** | The subset of `minecraft-data` shipped in `data/pc/`. |
| **internal hook** | A listener with priority ≥ 1000 that mutates state before user handlers. |
| **degraded** | A cluster state where tick callbacks exceed the budget at max groups. |
| **DOC_ISSUES** | The report of documentation/source inconsistencies. |
| **project internals** | Design and session records under the internals nav section, not user docs. |

## Next steps

- [Concepts overview](concepts/index.md)
- [API Reference](reference/api/index.md)
- [FAQ](faq.md)
