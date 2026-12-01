---
description: API reference for BotCluster, shared worlds, login staggering, claims, blackboard, path cache, roles and metrics.
---

# Swarm API

## What you'll learn

- The full `BotCluster` constructor and method surface.
- Shared-world, staggering and coordination types.
- Cluster events and metrics fields.

## `BotCluster`

```python
BotCluster(
    host,
    *,
    port=25565,
    version="1.8.9",
    clock=None,
    stagger=None,
    tick_groups=1,
    max_tick_groups=None,
    tick_budget_ms=50.0,
    reconnect=True,
    max_attempts=0,
    base_backoff=1.0,
    max_backoff=30.0,
    auto_respawn=True,
    use_srv=False,
    world_sharing=True,
    remove_on_kick=True,
    name_template="Bot{n}",
    rng=None,
)
```

**Raises:** `ValueError` for an empty host, `tick_groups < 1`, or `max_tick_groups < tick_groups`.

| Member | Signature | Summary |
|---|---|---|
| `bots` | property `Mapping[str, Bot]` | Managed bots by cluster name. |
| `connected_bots` | property `tuple[Bot, ...]` | Live connections. |
| `bot(name)` | `-> Bot` | Look up by cluster name. |
| `add_bot(auth=None, *, name=None, username=None, host=None, port=None, version=None, auto_respawn=None, join_timeout=None, world=None)` | `-> Bot` | Register a bot. |
| `spawn(count, *, name_template=None, auth_factory=None, **options)` | `-> list[Bot]` | Add generated bots. |
| `await remove_bot(name, *, close=True)` | `-> None` | Cancel supervisor and release state. |
| `start()` | `-> None` | Start drivers and supervisors (non-blocking). |
| `await wait_until_ready(*, timeout=30.0)` | `-> None` | Wait for every bot to spawn. |
| `await stop()` | `-> None` | Stop supervision and close every bot. |
| `await broadcast(message, *, command=False)` | `-> int` | Send to connected bots. |
| `await run_all(coro_factory)` | `-> list[T]` | Gather per-bot results. |
| `assign_role(name, role)` | `-> None` | Cooperation role. |
| `event(coro)` | decorator | Cluster handler (`on_bot_spawn`, …). |
| `await wait_for(event, *, check=None, timeout=None)` | `-> object` | Bus waiter. |
| `metrics()` | `-> ClusterMetrics` | Snapshot. |
| `metrics_text()` | `-> str` | Prometheus exposition. |

Also available: `registry`, `events`, `claims`, `blackboard`, `path_cache`, `roles`, `stagger`,
`degraded`.

```python
import asyncio
from pyflayer.swarm import BotCluster, BotSpawnEvent

async def main() -> None:
    cluster = BotCluster("127.0.0.1", tick_groups=2)
    cluster.spawn(4)
    async with cluster:
        await cluster.wait_until_ready(timeout=120)
        print(cluster.metrics_text())

asyncio.run(main())
```

## Cluster events

| Event | Fields |
|---|---|
| `BotSpawnEvent` | `bot` |
| `BotKickedEvent` | `bot`, `reason` |
| `BotReconnectEvent` | `bot` |
| `BotErrorEvent` | `bot`, `error` |

## `LoginStaggerPolicy`

```python
LoginStaggerPolicy(
    min_interval=4.0,
    *,
    max_interval=60.0,
    jitter=0.5,
    max_concurrency=1,
    clock=None,
    rng=None,
)
```

| Member | Summary |
|---|---|
| `interval` | Current spacing including backoff. |
| `in_flight` | Logins currently in `slot()`. |
| `multiplier` | Backoff multiplier. |
| `is_throttle_reason(reason)` | Static heuristic. |
| `record_throttle(reason="")` | Double the interval; return the new one. |
| `record_success()` | Reset to the base interval. |
| `slot()` | Async context manager reserving a login slot. |

**Raises:** `ValueError` for negative intervals or `max_concurrency < 1`.

## Claims

`ClaimRegistry`:

| Member | Summary |
|---|---|
| `version` | Increments on every accepted claim/release/expiry. |
| `claim(owner, pos, *, ttl=None, tag=None)` | `False` when already held. |
| `claim_region(owner, minimum, maximum, *, ttl=None, tag=None)` | All-or-nothing box. |
| `release(owner, pos)` / `release_region(owner, pos)` / `release_owner(owner)` | Release. |
| `owner_of(pos)` / `is_claimed(pos, *, by=None)` | Query. |
| `claims()` / `regions()` | Snapshots. |
| `expire()` | Drop expired; return count. |

`Claim` fields: `owner`, `pos`, `expires_at`, `tag`. `RegionClaim` fields: `owner`, `minimum`,
`maximum`, `expires_at`, `tag`, plus `contains(pos)`.

## Blackboard

`Blackboard`: `events`, `version`, `set(key, value, *, owner="", ttl=None)`,
`update(values, *, owner="")`, `get(key, default=None)`, `delete(key, *, owner="")`, `clear()`,
`snapshot()`, `await wait_for(key, *, timeout=None)`.

`BlackboardChangedEvent`: `key`, `value`, `previous`, `owner`, `version`.

## Path cache and roles

`PathCache(max_entries=256)`: `make_key(world, start, goal, *, version=0)`, `get`, `put`,
`invalidate`, `invalidate_world`, `clear`, `stats`. `PathCacheStats`: `hits`, `misses`, `entries`,
`evictions`, `hit_rate`.

`RoleRegistry`: `assign(bot, role)`, `role_of(bot)`, `holders(role)`, `release(bot)`, `clear()`,
`snapshot()`.

## Shared worlds

`SharedWorld` (a `World` subclass) and `SharedWorldRegistry` are documented in the
[World API](world.md#shared-stores-swarm).

## Metrics

`ClusterMetrics` fields: `bots`, `shared`, `tick_groups`, `tick_ms_avg`, `tick_ms_p99`,
`measured_tps`, `dropped_ticks`, `catch_up_ticks`, `claims`, `claim_regions`, `blackboard_keys`,
`path_cache_hits`, `path_cache_misses`, `degraded`. Properties: `total`, `connected`, `spawned`,
`chunks`, `chunk_bytes`; methods `as_dict()`, `to_prometheus()`.

`BotMetrics` fields: `name`, `username`, `connected`, `spawned`, `dead`, `health`, `food`,
`dimension`, `position`, `tick_group`, `role`.

## Exhaustive reference

::: pyflayer.swarm.cluster

::: pyflayer.swarm.stagger

::: pyflayer.swarm.coordinator

::: pyflayer.swarm.shared

::: pyflayer.swarm.metrics

## Next steps

- [Concepts: multi-bot swarms](../../concepts/swarm.md)
- [World API](world.md)
- [Roadmap](../../roadmap.md)
