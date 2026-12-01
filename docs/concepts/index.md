---
description: The mental model behind mcflayer: one bot, five cooperating layers, and an async event bus.
---

# Concepts overview

## What you'll learn

- The five layers inside a `Bot` and what each one owns.
- Which layer you should reach for when you have a problem.
- The vocabulary used consistently across these docs.

## One bot, five layers

```mermaid
flowchart TB
    subgraph Bot
        P[Protocol client<br/>bytes to packets]
        W[World<br/>chunks, blocks, entities]
        Ph[Physics<br/>20 TPS simulation]
        A[Actions + A*<br/>who controls the body]
        E[Event bus<br/>typed deliveries]
    end
    P --> W
    P --> E
    W --> Ph
    W --> A
    A --> Ph
    Ph --> P
    E --> H[Your handlers]
```

| Layer | Owns | You touch it through |
|---|---|---|
| Protocol | Socket framing, login, encryption, packet codecs | `bot.client`, rarely |
| World | Chunk columns, block states, entities, raycasts | `bot.world`, `bot.find_blocks()` |
| Physics | Player position, velocity, collision, movement packets | `bot.set_movement()`, `bot.look()`, `bot.actions` |
| Actions | Resource leases, priorities, preemption, A* execution | `bot.actions`, `bot.scheduler` |
| Events | Typed notifications and waiting | `@bot.event`, `bot.wait_for()`, `bot.expect()` |

The `Bot` is a **composition root**: it wires these layers together and forwards packet handlers
to them. It is not a god object you subclass to change behaviour; you register handlers and submit
actions instead.

## The control rule

Only the **action scheduler** should be the long-term writer of movement, look and hand controls.
Raw `bot.set_movement()` / `bot.look()` calls are fine for experiments and for code that owns the
bot exclusively, but two coroutines calling them at once will fight. `bot.actions.goto(...)` takes a
lease on the movement resources and resolves conflicts by priority.

```python
# Experimental / exclusive use
bot.set_movement(forward=1.0)
await asyncio.sleep(1)
bot.stop_movement()

# Cooperative use
handle = bot.actions.goto(target)
await handle
```

See [Pathfinding and actions](pathfinding-actions.md) for the full model.

## Push versus pull

mcflayer gives you both styles:

- **Push:** handlers run when something happens (`on_chat`, `on_spawn`, `on_block_update`).
- **Pull:** `await bot.wait_for(Event)` returns the next matching event.
- **Stream:** `async for event in bot.events.stream(Event)` consumes events lazily with backpressure.

Use push handlers for ongoing behaviour, `wait_for` for step-by-step scripts, and streams when the
consumer is slower than the producer.

## Time is injected

Every timer (reconnect backoff, chat rate limiting, event wait timeouts, tick scheduling) uses a
`Clock`. Production uses `MonotonicClock`; tests use `FakeClock` to advance time instantly. Pass
`clock=` to `Bot` when you need deterministic tests.

## Data is versioned

`McData.load("1.8.9")` loads the bundled `minecraft-data` subset and exposes block, item, entity,
biome, effect, food and collision registries. `Features.for_version()` answers version questions
such as "is this position encoding xzy?". Protocol code asks feature flags instead of scattering
version checks.

## Vocabulary

| Term | Meaning |
|---|---|
| **Event** | A frozen dataclass such as `ChatEvent` describing something that happened. |
| **Handler** | An `async def on_<name>(event)` function registered on a bot or cog. |
| **Lease** | A token granting an action the right to write controls. Revocable on preemption. |
| **Action** | A schedulable unit of behaviour (`GoTo`, `Dig`, `Place`, `Eat`, …). |
| **Tick** | One 50 ms physics step (20 TPS). |
| **Swarm** | A `BotCluster` supervising many bots with shared chunks and staggered logins. |
| **Extension** | A module with `setup(bot)` / `teardown(bot)` loaded by the commands layer. |

The full list is in the [Glossary](../glossary.md).

## Next steps

- [asyncio and the event loop](asyncio.md) — the one prerequisite for everything else.
- [Connections and lifecycle](connection.md) — what `connect()` actually does.
- [Events](events.md) — the primary integration point.
