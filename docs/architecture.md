---
description: How mcflayer is layered, how data flows from bytes to actions, and the decisions that keep it stable.
---

# Architecture

## What you'll learn

- The layer map and the allowed dependency direction.
- How a packet travels from the socket to your handler.
- The core design decisions (ADRs) that constrain the library.
- Where to read the deeper design records.

This page explains the shipped architecture. The historical design records, session logs and
acceptance gates live under [Project internals](internals/index.md).

## Design stance

mcflayer borrows discord.py's *shape*, not its surface: decorators, cogs, `tasks.loop`, converters,
checks, and a typed event bus. Minecraft has no slash commands, permissions or guilds, so those
concepts do not exist. `ext.commands` is inspired by, never a port of, discord.py.

## Layer map

```mermaid
flowchart TB
    L8[swarm]
    L7[ext.commands / ext.tasks]
    L6[bot]
    L5[actions / pathfinder]
    L4[physics]
    L3[world]
    L2[protocol]
    L1[data / events]
    L0[errors / models / _internal]
    L8 --> L7
    L7 --> L6
    L6 --> L5
    L5 --> L4
    L4 --> L3
    L3 --> L2
    L2 --> L1
    L1 --> L0
```

A module may import only from its own layer or lower layers. The two documented exceptions are that
`world` may import `data` registries and `physics` may import `world` read-only views. This is
enforced by `import-linter` in CI.

| Layer | Responsibility |
|---|---|
| L0 | Pure values, errors, clocks, utilities. |
| L1 | `minecraft-data` registries and the typed event bus. |
| L2 | Bytes ⇄ packets, state machine, auth, crypto. |
| L3 | Chunks, blocks, entities, dimensions. |
| L4 | The 20 TPS simulation. |
| L5 | Behaviours: actions and pathfinding. |
| L6 | `Bot`: composition root and packet handlers. |
| L7 | Commands, cogs, extensions and loops. |
| L8 | Multi-bot clusters and shared worlds. |

## Packet-to-handler flow

```mermaid
sequenceDiagram
    participant Socket
    participant Connection
    participant Codec
    participant Client
    participant Bot
    participant Bus as EventBus
    participant Hooks as Internal hooks
    participant User as User handler
    Socket->>Connection: frame bytes
    Connection->>Codec: decode
    Codec-->>Client: Packet
    Client-->>Bot: packet
    Bot->>Bot: mutate world/inventory/state
    Bot->>Bus: dispatch(Event)
    Bus->>Hooks: priority >= 1000
    Bus->>User: listeners (scheduled tasks)
```

State is updated **before** user handlers run. When your `on_block_update` fires, the world already
reflects the change. Internal hooks use priority ≥ 1000 so they run first.

## Core decisions

| # | Decision |
|---|---|
| ADR-1 | Single-threaded asyncio. World memory mutates only on the loop; CPU work uses immutable snapshots. |
| ADR-2 | Layered imports enforced in CI; cross-layer calls use `typing.Protocol`. |
| ADR-3 | The protocol layer knows nothing about game semantics. |
| ADR-4 | Internal state syncs before user code (priority ≥ 1000). |
| ADR-5 | Only a lease holder writes controls; the physics engine is the sole movement-packet producer. |
| ADR-6 | Chunk sections are persistent and copy-on-write, so snapshots are cheap and thread-safe. |
| ADR-7 | Version-specific schema is data-driven, with native codecs for hot or unrepresentable packets. |
| ADR-8 | Time is injected (`Clock`); nothing calls `time.monotonic()` or `asyncio.sleep` outside `_internal/clock.py`. |
| ADR-9 | Every public async API is cancellation-safe; cleanup is in `finally`. |
| ADR-10 | One error tree rooted at `PyFlayerError`. |
| ADR-11 | Commands are opt-in prefix/addressing; `command_prefix=` is rejected. |
| ADR-12 | Optional native accelerators are private and never required. |

## Concurrency model

- One event loop owns all mutable state.
- The `TickDriver` advances physics on absolute deadlines, compensating for drift and capping catch-up.
- A* runs on a worker against a `WorldSnapshot`.
- Actions serialise control writes through leases.
- Swarms spread bots across a small number of tick drivers.

## Data flow and ownership

```mermaid
flowchart LR
    World[(World chunks)] --> Physics
    World --> Planner
    Planner --> Snapshot[(WorldSnapshot)]
    Snapshot --> AStar
    AStar --> Path
    Path --> Executor
    Lease --> Executor
    Executor --> Controls
    Controls --> Physics
    Physics --> Movement
    Movement --> Server
```

- `Bot` owns `World`, `EntityTracker`, `Inventory`, `EventBus`, `ActionScheduler`, `PhysicsEngine`.
- Actions never send packets; they write controls. Physics turns controls into movement packets.
- The swarm owns shared world stores and tick groups; each bot sees a refcounted view.

## Error and time policy

Errors are typed and hierarchical ([Errors API](reference/api/errors.md)). Time is always injected so
`FakeClock` can drive tests, loops, cooldowns and backoff deterministically.

## Testing strategy

| Layer | How it is verified |
|---|---|
| Data / codecs | Golden byte vectors and round-trip property tests. |
| Protocol | `FakeServer` loopback with compression and encryption. |
| World / physics | Fixtures plus invariant tests. |
| Actions / pathfinding | Deterministic scheduler tests and planner tests. |
| Commands / tasks | Unit tests under `FakeClock`. |
| Swarm | Shared-store refcount, staggering, coordination and metrics tests. |

Live acceptance (multi-bot soak, anti-cheat) is environment-dependent and tracked in
[Roadmap](roadmap.md).

## Deeper design records

The full module responsibilities, packaging notes and historical design decisions live in
[Project internals](internals/index.md) and the handoff documents. They are kept separate because they
describe intent and history, not the user-facing contract.

## Next steps

- [Contributing](contributing.md) — how to work in this layout.
- [Concepts overview](concepts/index.md) — the mental model for users.
- [Roadmap](roadmap.md) — what remains unverified.
