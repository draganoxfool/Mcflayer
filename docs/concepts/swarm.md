---
description: Run many bots on one server with shared chunks, tick groups, staggered logins and cooperation primitives.
---

# Multi-bot swarms

## What you'll learn

- When a `BotCluster` is worth the complexity.
- How shared worlds, tick groups and login staggering work.
- How to claim blocks, use the blackboard and assign roles.
- What is verified and what still needs a live soak.

## When to use a cluster

Use a `BotCluster` when you need **many bots on one server** and want them to:

- share decoded chunk storage instead of each holding a copy;
- spread physics callbacks across a few tick drivers;
- log in gradually so the server does not throttle or ban them;
- survive one bot failing without cancelling the rest;
- cooperate through claims, a blackboard and a shared path cache.

For one bot, use `Bot` directly. Every cluster feature is opt-in.

```mermaid
flowchart TB
    C[BotCluster] --> S[LoginStaggerPolicy]
    C --> D1[TickDriver 0]
    C --> D2[TickDriver 1]
    C --> R[SharedWorldRegistry]
    R --> Store[(ChunkStore per dimension)]
    C --> B1[Bot0]
    C --> B2[Bot1]
    C --> B3[Bot2]
    B1 --> Store
    B2 --> Store
    B3 --> Store
    C --> Co[Claims / Blackboard / Roles / PathCache]
```

## A minimal cluster

```python
import asyncio
from pyflayer.swarm import BotCluster, BotSpawnEvent

async def main() -> None:
    cluster = BotCluster("127.0.0.1", tick_groups=2, world_sharing=True)
    cluster.spawn(4)                      # Bot0 .. Bot3

    @cluster.event
    async def on_bot_spawn(event: BotSpawnEvent) -> None:
        print(event.bot.username, "spawned at", event.bot.position)

    async with cluster:
        await cluster.wait_until_ready(timeout=120)
        print(cluster.metrics_text())

asyncio.run(main())
```

`cluster.spawn(count)` creates bots with generated names from `name_template`
(`"Bot{n}"` by default). Use `cluster.add_bot(auth=..., name=...)` for explicit control.

## Construction knobs

| Argument | Default | Effect |
|---|---|---|
| `host`, `port`, `version` | required / 25565 / `1.8.9` | Shared server and data version. |
| `stagger` | `LoginStaggerPolicy()` | Spacing, jitter and throttle backoff. |
| `tick_groups` | 1 | Number of tick drivers; bots are spread round-robin. |
| `max_tick_groups` | `max(4, tick_groups)` | Cap for automatic degradation. |
| `tick_budget_ms` | 50.0 | Per-group callback budget; exceeding p99 adds a group. |
| `reconnect`, `max_attempts`, `base_backoff`, `max_backoff` | on / unlimited / 1 s / 30 s | Supervised reconnect policy. |
| `world_sharing` | `True` | Co-located bots share one `ChunkStore`. |
| `remove_on_kick` | `True` | Non-throttle kicks remove the bot instead of retrying. |
| `name_template` | `"Bot{n}"` | Name and username template. |
| `rng` | new `random.Random` | Inject a seeded RNG in tests. |

## Shared worlds

The registry owns one `ChunkStore` per `(server, dimension)`. Each bot gets a `SharedWorld` **view**
that holds refcounts for the chunks that bot has loaded. When every bot releases a chunk, it is
collected.

```python
view = cluster.registry.view(bot_id=1)
print(view.held)                       # chunks this view references
print(view.store.stats())              # chunk/ref/memory counters
```

A bot only sees blocks from chunks **its view references**, even though the bytes are shared. This
matches each bot's actual server view distance.

!!! note "Data version must match"
    World sharing assumes identical block-state semantics. All bots must use the cluster's
    `version`, and the cluster warns if `add_bot` is given a different host.

## Tick groups

One driver calling dozens of physics callbacks can exceed 50 ms. The cluster spreads bots across
drivers. When a group's p99 callback time exceeds `tick_budget_ms`, the cluster can add a group up to
`max_tick_groups` and sets `cluster.degraded` when it cannot.

Each bot in a cluster is constructed with `tick_driver=` and therefore does not start its own loop;
the cluster calls `bot.physics_tick(tick)`.

## Login staggering

`LoginStaggerPolicy` spaces login starts and backs off after throttle-style kicks:

```python
from pyflayer.swarm import BotCluster, LoginStaggerPolicy

policy = LoginStaggerPolicy(min_interval=4.0, max_interval=60.0, jitter=0.5, max_concurrency=1)
cluster = BotCluster(host, stagger=policy)
```

| Method | Purpose |
|---|---|
| `interval` | Current spacing including backoff. |
| `record_throttle(reason)` | Double the interval after a throttle kick. |
| `record_success()` | Return to the base interval. |
| `is_throttle_reason(reason)` | Heuristic for rate limiting versus a ban. |
| `slot()` | Async context manager reserving a login slot. |

Throttle detection is a heuristic. Verify against your server's actual kick messages.

## Cooperation primitives

### Claims

```python
from pyflayer.models import BlockPos

pos = BlockPos(10, 64, 10)
if cluster.claims.claim("Miner0", pos, ttl=60, tag="ore"):
    ...
cluster.claims.claim_region("Builder", BlockPos(0, 60, 0), BlockPos(15, 70, 15), ttl=300)
cluster.claims.release("Miner0", pos)
owner = cluster.claims.owner_of(pos)
```

Claims are advisory. They do not stop a bot; they stop cooperating code.

### Blackboard

```python
cluster.blackboard.set("target", pos.to_tuple(), owner="leader")
target = cluster.blackboard.get("target")
value = await cluster.blackboard.wait_for("target", timeout=30)
```

Every change dispatches `BlackboardChangedEvent` with key, value, previous value, owner and version.

### Roles

```python
cluster.assign_role("Miner0", "miner")
cluster.roles.holders("miner")
```

At most one role per bot; assignment replaces the previous role.

### Shared path cache

```python
cluster.path_cache.stats.hit_rate
cluster.path_cache.invalidate_world(("host:25565", 0))
```

`PathCache` is an LRU keyed by world, start, goal and a version counter. Planner results can reuse
it across bots walking the same route.

## Supervision and events

| Event | Fires when |
|---|---|
| `BotSpawnEvent` | A managed bot reaches spawn. |
| `BotReconnectEvent` | A managed bot reconnects. |
| `BotKickedEvent` | A managed bot is kicked. |
| `BotErrorEvent` | A bot failed but the cluster continued. |

```python
@cluster.event
async def on_bot_kicked(event: BotKickedEvent) -> None:
    print(event.bot.username, "kicked:", event.reason)
```

`cluster.bots` is a read-only mapping; `cluster.connected_bots` filters live connections.
`cluster.broadcast("hi")` sends chat to every connected bot and returns the count.

## Metrics

```python
snapshot = cluster.metrics()
print(snapshot.total, snapshot.connected, snapshot.spawned)
print(snapshot.as_dict())
print(cluster.metrics_text())     # Prometheus text exposition
```

`ClusterMetrics` includes per-bot health/position/role, shared chunk counts and bytes, tick group
count, average and p99 tick time, measured TPS, dropped/catch-up ticks, claim counts, blackboard
keys and path-cache hits/misses.

## What is verified

- Cluster construction, shared-world refcounting, staggering policy, claims, blackboard, roles,
  path cache and metrics are covered by unit tests.
- A **live long-running multi-bot soak** against a production server is not part of this repository's
  verification. Treat throughput and anti-cheat behaviour as environment-dependent.

## Gotchas

!!! warning "One account per bot"
    Each bot needs a distinct account. Reusing a username kicks the earlier session.

!!! warning "Kicks are not all throttles"
    `is_throttle_reason` is a heuristic. A real ban looks like a throttle to a regex; do not rely on
    automatic retry for production accounts.

## Next steps

- [Swarm API](../reference/api/swarm.md) — every class and method.
- [Errors and reconnect](errors.md) — the cluster's reconnect policy.
- [Roadmap](../roadmap.md) — which live gates remain.
