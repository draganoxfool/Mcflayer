---
description: The exception tree, reconnect policy, and logging namespaces for mcflayer.
---

# Errors, reconnect and logging

## What you'll learn

- Which exception to catch for which failure.
- How `run()` reconnect and backoff behave.
- How to turn on library logging without flooding your output.
- Which errors are bugs and which are environment problems.

## The exception tree

```mermaid
flowchart TB
    Base[PyFlayerError] --> Protocol[ProtocolError]
    Protocol --> Malformed[MalformedPacket]
    Protocol --> Unknown[UnknownPacket]
    Protocol --> Framing[FramingError]
    Protocol --> Compression[CompressionError]
    Protocol --> State[StateError]
    Protocol --> Version[UnsupportedVersion]
    Protocol --> Type[UnsupportedType]
    Base --> Feature[UnsupportedFeatureError]
    Base --> Closed[ConnectionClosed]
    Base --> Auth[AuthError]
    Base --> Login[LoginRejected]
    Base --> Kick[KickedError]
    Base --> Data[DataError]
    Data --> Missing[MissingRegistryEntry]
    Base --> World[WorldError]
    World --> Chunk[ChunkNotLoaded]
    World --> Bounds[OutOfWorldBounds]
    Base --> Action[ActionError]
    Action --> Busy[ActionBusy]
    Action --> Preempted[ActionPreempted]
    Action --> Cancelled[ActionCancelled]
    Action --> Failed[ActionFailed]
    Action --> Revoked[LeaseRevoked]
    Base --> Path[PathError]
    Path --> NoPath[NoPath]
    Path --> Timeout[PathTimeout]
    Base --> Ext[ExtensionError]
```

| Exception | Catch it to… |
|---|---|
| `PyFlayerError` | Catch everything the library raises on purpose. |
| `ConnectionClosed` | Handle an unexpected socket close. |
| `KickedError` | Read `exc.reason` (a `ChatComponent`) and stop. |
| `LoginRejected` | Read the refusal reason; fix credentials or server config. |
| `AuthError` | Report a bad name or failed Microsoft/session join. |
| `UnsupportedVersion` | Fall back to a version with bundled data. |
| `UnsupportedFeatureError` | Read `feature` and `version`; the operation is not implemented for that version. |
| `ChunkNotLoaded` / `OutOfWorldBounds` | Use `block_state_id_or()` or guard the query. |
| `ActionBusy` | Retry later, queue, or lower the priority. |
| `ActionPreempted` | Accept that something more important took over. |
| `ActionFailed` | Inspect the action's message and context. |
| `NoPath` | Try a nearer goal, load more chunks, or allow a partial path. |
| `PathTimeout` | Raise the search budget or simplify the goal. |

Full signatures live in the [Errors API](../reference/api/errors.md).

## Catching correctly

```python
from pyflayer.errors import NoPath, PyFlayerError

try:
    await bot.actions.goto(target)
except NoPath as exc:
    print("unreachable; partial:", getattr(exc, "partial", None))
except PyFlayerError as exc:
    print("library error:", exc)
```

Do not catch `BaseException` around bot code unless you re-raise `CancelledError`. Cancellation is
control flow, not an error.

## Reconnect

`reconnect` is a property of `Bot.run()`, not `connect()`:

```python
bot = Bot("Steve", host="127.0.0.1", reconnect=True, max_backoff=30.0)
await bot.connect()
await bot.run()     # reconnects until close() or a kick
```

| Failure during run | Behaviour with `reconnect=True` |
|---|---|
| `ConnectionClosed` | Retry with exponential backoff. |
| `ProtocolError` / `TimeoutError` | Retry with backoff. |
| `KickedError` | Dispatch `DisconnectEvent`, then re-raise; no retry. |
| `AuthError` / `LoginRejected` | Not retried by `run()`. |
| `bot.close()` called | Stops immediately. |

Backoff starts at 1 s, doubles, is capped at `max_backoff`, and is jittered by up to 25%. It resets
after a successful join.

For many bots, let `BotCluster` own the policy: cluster bots use `reconnect=False` internally and
the supervisor retries with its own attempt limit and throttle awareness.

## Avoiding thundering herds

If fifty bots reconnect at once, the server may throttle or ban them. `LoginStaggerPolicy` serialises
and spaces logins. For a handful of bots, add jitter to your own retry loop:

```python
import asyncio, random

async def connect_forever(bot):
    delay = 1.0
    while True:
        try:
            await bot.connect()
            await bot.run()
            return
        except Exception:
            await asyncio.sleep(min(30.0, delay) * (1 + random.random() * 0.25))
            delay *= 2
```

## Logging

Library loggers live under `pyflayer.<module>` (for example `pyflayer.bot`, `pyflayer.swarm`).
Configure them explicitly:

```python
import logging
from pyflayer._internal.log import configure

configure(logging.INFO)                 # stderr handler on the "pyflayer" namespace
logging.getLogger("pyflayer").setLevel(logging.DEBUG)
```

`configure()` is idempotent and never touches the root logger.

| Logger | Useful for |
|---|---|
| `pyflayer.bot` | Reconnect, unhandled packets, protocol warnings. |
| `pyflayer.events` | Listener failures. |
| `pyflayer.ext.commands` | Command errors and extension loading. |
| `pyflayer.ext.tasks` | Loop failures. |
| `pyflayer.actions` | Scheduler decisions. |
| `pyflayer.swarm` | Supervision, tick degradation, staggering. |
| `pyflayer.pathfinder` | Planning failures. |

!!! warning "Debug logs are per packet"
    `DEBUG` on `pyflayer.bot` logs every unhandled play packet. On a busy server this is a lot of
    output and can itself slow the loop. Use it for short captures, not long soaks.

## Distinguishing bugs from environment

| Observation | Likely category |
|---|---|
| A packet decodes but a field is missing | Bug: report with the version and raw payload. |
| `moved too quickly` / setbacks | Physics/protocol mismatch or server anti-cheat. |
| `NoPath` in a region you can see | Chunks not loaded, or a hazard the planner refuses. |
| Random disconnects under load | Event loop stalls or server throttling. |
| `UnsupportedVersion` | Data missing; not a runtime bug. |

Record bugs in [DOC_ISSUES](../DOC_ISSUES.md) if they are documentation inconsistencies, or open a
repository issue with a reproduction.

## Next steps

- [Errors API](../reference/api/errors.md) — every exception and its fields.
- [Connection lifecycle](connection.md) — where these errors originate.
- [FAQ / Troubleshooting](../faq.md) — symptom-to-fix table.
