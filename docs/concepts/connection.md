---
description: The connection lifecycle: construct, connect, spawn, run, reconnect and close a bot safely.
---

# Connections and lifecycle

## What you'll learn

- The exact order of `connect()`, `run()` and `close()`, and what each returns.
- Why Join Game and Spawn are different events.
- How reconnect, backoff and authentication failures behave.
- How to run several bots without one failure taking down the rest.

## Lifecycle at a glance

```mermaid
stateDiagram-v2
    [*] --> Constructed: Bot(...)
    Constructed --> Handshake: connect()
    Handshake --> Joined: Login Success + Join Game
    Joined --> Spawned: position packet
    Spawned --> Spawned: physics ticks
    Spawned --> Dead: health reaches 0
    Dead --> Spawned: respawn + position
    Spawned --> Disconnected: close / kick / network error
    Joined --> Disconnected: close / error
    Disconnected --> Handshake: run() with reconnect=True
    Disconnected --> [*]: run() returns or close()
```

| Stage | Flag / event | What is available |
|---|---|---|
| Constructed | — | Data loaded; world, inventory and scheduler exist but are empty. |
| Login success | `LoginEvent` | `bot.username`, `bot.uuid` are set. |
| Joined | `JoinEvent` | `bot.entity_id`, game mode, dimension. `connect()` returns here. |
| Spawned | `SpawnEvent` | `bot.position`, physics starts, chunks may still be streaming. |
| Dead | `DeathEvent` | Scheduler barrier active; auto-respawn may be running. |
| Closed | `DisconnectEvent` | `bot.closed` is `True`; `close()` is idempotent. |

## Constructing

```python
from pyflayer import Bot

bot = Bot(
    "Steve",                 # offline username; ignored when auth supplies a name
    host="127.0.0.1",
    port=25565,
    version="1.8.9",
    auth=None,               # None -> offline auth for an offline-mode server
    clock=None,              # None -> MonotonicClock
    use_srv=True,
    auto_respawn=True,
    reconnect=False,
    max_backoff=30.0,
    join_timeout=20.0,
    world=None,
    tick_driver=None,
)
```

| Argument | Default | Notes |
|---|---|---|
| `username` | `None` | Offline-mode name. Online auth supplies the real name. |
| `host` / `port` | `""` / `25565` | Can be overridden in `connect(host=, port=)`. |
| `version` | `"1.8.9"` | Loads the matching data snapshot at construction time. |
| `auth` | `None` | `OfflineAuth`, `MicrosoftAuth`, or a custom `AuthProvider`. |
| `clock` | `None` | Inject a `FakeClock` in tests. |
| `use_srv` | `True` | Resolve `_minecraft._tcp.<host>` before connecting. |
| `auto_respawn` | `True` | Sends `client_command(perform_respawn)` on death. |
| `reconnect` | `False` | Only `run()` reconnects; `connect()` always makes one attempt. |
| `max_backoff` | `30.0` | Reconnect delay cap in seconds. |
| `join_timeout` | `20.0` | How long `connect()` waits for Join Game. |
| `world` | `None` | Inject a `SharedWorld` in swarm mode. |
| `tick_driver` | `None` | Inject a driver; swarm mode calls `physics_tick()` itself. |

!!! note "Version at construction"
    `version` is consumed by `McData.load()` in `__init__`. Changing `bot.version` later does not
    reload data. Create a new bot to change versions.

## Connecting

```python
join = await bot.connect()
print(join.entity_id, join.dimension, join.level_type)
```

`connect()`:

1. Resets per-session state (health, players, world, inventory, experience).
2. Creates a `ProtocolClient` and performs TCP connect, handshake, login, optional encryption and
   compression, then enters Play.
3. Dispatches `ConnectEvent`, then `LoginEvent`.
4. Reads packets until Join Game arrives, dispatching `JoinEvent` and sending client settings.
5. Returns that `JoinEvent`; raises `TimeoutError`, `KickedError`, `LoginRejected` or an auth error
   otherwise.

You can override the address per call:

```python
await bot.connect(host="other.example.net", port=25566)
```

### Errors from connect

| Exception | Meaning |
|---|---|
| `TimeoutError` | Join Game did not arrive within `join_timeout`. |
| `KickedError` | The server kicked during login; inspect `exc.reason`. |
| `LoginRejected` | The server refused the login with a reason component. |
| `AuthError` | Offline name invalid, Microsoft flow failed, or session join failed. |
| `ConnectionClosed` / `ProtocolError` | Network or framing failure. |

A failed `connect()` closes the half-open socket and stops the tick loop before re-raising, so it is
safe to retry.

## Running

`run()` requires a previous successful `connect()`:

```python
await bot.connect()
await bot.run()
```

It reads packets until the connection ends. When `reconnect=True`, it reconnects with exponential
backoff (1 s, doubling, capped at `max_backoff`, jittered) and resumes. Auth errors and bans are not
retried. A kick is re-raised after dispatch, so wrap it if you want to continue:

```python
bot = Bot("Steve", host="127.0.0.1", reconnect=True)
try:
    await bot.connect()
    await bot.run()
except KickedError as exc:
    print("kicked:", exc.reason.plain_text())
finally:
    await bot.close()
```

!!! warning "run() owns the reader"
    Do not run two `run()` calls on one bot. If you need a supervisor, run one reader task and
    perform work in separate tasks or action handles.

## Waiting for spawn

```python
await bot.connect()
spawn = await bot.wait_for(SpawnEvent, timeout=30)
```

The first server position packet sets `bot.position`, initialises `physics_state`, sends the
teleport confirmation and starts the physics driver. Before this, `bot.position` is `None` even
though `bot.joined` is `True`.

## Closing

```python
await bot.close()
```

`close()`:

- sets `closed = True` so reconnect stops;
- cancels every scheduled action;
- stops the survival monitor and physics driver;
- closes the protocol client.

It is idempotent. Use `try/finally` or `async with`:

```python
async with Bot("Steve", host="127.0.0.1") as bot:
    await bot.wait_for(SpawnEvent)
    await bot.chat("hello")
```

## Reconnect strategy

| Setting | Behaviour |
|---|---|
| `reconnect=False` (default) | `run()` returns after a disconnect. |
| `reconnect=True` | `run()` retries until `close()` or a kick/auth failure. |
| `max_backoff` | Caps the exponential delay. |
| `bot._backoff` | Internal current delay; resets to 1 s after a successful join. |

For multi-bot use, let `BotCluster` own reconnect policy: cluster bots are created with
`reconnect=False` and supervised by the cluster, so one bot's failure never cancels the others.

## One bot per account

A Minecraft account cannot be logged in twice at once. If two `Bot` instances share a username on
an online-mode server, the second login kicks the first. Use distinct accounts for a swarm.

## Next steps

- [Events](events.md) — what `connect()` and `run()` dispatch.
- [Errors, reconnect and logging](errors.md) — the full exception tree.
- [Swarms](swarm.md) — supervised reconnects for many bots.
