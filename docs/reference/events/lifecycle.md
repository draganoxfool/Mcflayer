---
description: Lifecycle and session events: connect, login, join, spawn, respawn, death, health, kick, disconnect, errors, dimension and experience.
---

# Lifecycle and session events

## What you'll learn

- The order events arrive during login and spawn.
- What each lifecycle payload contains.
- Which lifecycle events fire on reconnect, death and clean shutdown.

All events below are dispatched on `bot.events`.

---

## `ConnectEvent` → `on_connect`

**Fires when:** the protocol client has completed TCP connect, handshake and login, immediately
before `LoginEvent`. Not fired for a failed connection attempt.

| Field | Type | Description |
|---|---|---|
| `host` | `str` | Host used for this connection. |
| `port` | `int` | Port used. |
| `protocol` | `int` | Protocol number advertised (47 for 1.8.9). |

```python tab="Decorator"
@bot.event
async def on_connect(event: ConnectEvent) -> None:
    print(event.host, event.port, event.protocol)
```

```python tab="Waiter"
event = await bot.wait_for(ConnectEvent, timeout=15)
```

**Notes:** Register before calling `connect()`, or this event is missed.

---

## `LoginEvent` → `on_login`

**Fires when:** Login Success was received and the connection is entering Play.

| Field | Type | Description |
|---|---|---|
| `username` | `str` | Authenticated username. |
| `uuid` | `str` | Canonical dashed UUID. |

```python tab="Decorator"
@bot.event
async def on_login(event: LoginEvent) -> None:
    print(event.username, event.uuid)
```

```python tab="Waiter"
event = await bot.wait_for(LoginEvent, timeout=15)
```

**Notes:** `bot.username` and `bot.uuid` are already updated when this fires.

---

## `JoinEvent` → `on_join`

**Fires when:** Join Game (1.8 `login`) was handled. `connect()` returns this object.

| Field | Type | Description |
|---|---|---|
| `entity_id` | `int` | The bot's entity id. |
| `game_mode` | `int` | Vanilla game mode id. |
| `dimension` | `int` | Dimension id. |
| `difficulty` | `int` | World difficulty. |
| `max_players` | `int` | Server slot count. |
| `level_type` | `str` | Level type string. |

```python tab="Decorator"
@bot.event
async def on_join(event: JoinEvent) -> None:
    print("joined as entity", event.entity_id)
```

```python tab="Waiter"
event = await bot.wait_for(JoinEvent, timeout=30)
```

**Notes:** Joined is not spawned. `bot.position` is still unset.

---

## `SpawnEvent` → `on_spawn`

**Fires when:** the first server position packet after a join or respawn is applied. It sets
`bot.position`, initialises physics, sends the teleport confirmation and starts the physics driver.

| Field | Type | Description |
|---|---|---|
| `position` | `Vec3` | Spawn position. |
| `yaw` | `float` | Yaw in degrees (default `0.0`). |
| `pitch` | `float` | Pitch in degrees (default `0.0`). |

```python tab="Decorator"
@bot.event
async def on_spawn(event: SpawnEvent) -> None:
    print("spawned at", event.position)
```

```python tab="Waiter"
event = await bot.wait_for(SpawnEvent, timeout=30)
```

**Notes:** Fires again after a respawn once the next position packet arrives. Chunks may still be
streaming when it fires.

---

## `RespawnEvent` → `on_respawn`

**Fires when:** a Respawn packet is received. The bot clears world/entities/physics, applies the new
dimension and releases the death barrier.

| Field | Type | Description |
|---|---|---|
| `dimension` | `int` | New dimension id. |

```python tab="Decorator"
@bot.event
async def on_respawn(event: RespawnEvent) -> None:
    print("respawned in dimension", event.dimension)
```

```python tab="Waiter"
event = await bot.wait_for(RespawnEvent, timeout=60)
```

**Notes:** `DimensionChangeEvent` follows only if the id changed. A new `SpawnEvent` follows when the
position packet arrives.

---

## `DeathEvent` → `on_death`

**Fires when:** a health update sets health to zero and the bot was not already dead.

| Field | Type | Description |
|---|---|---|
| `health` | `float` | Health value (zero or below). |

```python tab="Decorator"
@bot.event
async def on_death(event: DeathEvent) -> None:
    print("died, health =", event.health)
```

```python tab="Waiter"
event = await bot.wait_for(DeathEvent, timeout=600)
```

**Notes:** The scheduler barrier is enabled and controls are cleared. With `auto_respawn=True`
(default) the bot immediately sends the respawn command.

---

## `HealthEvent` → `on_health`

**Fires when:** every health/food update packet, including the death update (before `DeathEvent`).

| Field | Type | Description |
|---|---|---|
| `health` | `float` | Current health (0–20). |
| `food` | `int` | Food level (0–20). |
| `saturation` | `float` | Saturation. |

```python tab="Decorator"
@bot.event
async def on_health(event: HealthEvent) -> None:
    print(event.health, event.food, event.saturation)
```

```python tab="Waiter"
event = await bot.wait_for(HealthEvent, check=lambda e: e.health < 10, timeout=120)
```

**Notes:** Not fired at join; the bot starts at health 20 / food 20 until the server sends values.

---

## `KickEvent` → `on_kick`

**Fires when:** a kick/disconnect packet arrives. Dispatched immediately before `KickedError` is
raised.

| Field | Type | Description |
|---|---|---|
| `reason` | `ChatComponent` | Parsed reason component. |
| `reason_text` | `str` | Flattened plain text. |

```python tab="Decorator"
@bot.event
async def on_kick(event: KickEvent) -> None:
    print("kicked:", event.reason_text)
```

```python tab="Waiter"
event = await bot.wait_for(KickEvent, timeout=300)
```

**Notes:** `bot.kick_reason` is set. Kicks are not retried by `run()`.

---

## `DisconnectEvent` → `on_disconnect`

**Fires when:** `run()`'s packet loop ends because of a kick, a socket close, a protocol error, or a
failed reconnect attempt.

| Field | Type | Description |
|---|---|---|
| `reason` | `str` | Error text, or `"closed"`. |
| `error` | `BaseException \| None` | The underlying exception, if any. |

```python tab="Decorator"
@bot.event
async def on_disconnect(event: DisconnectEvent) -> None:
    print("disconnected:", event.reason, repr(event.error))
```

```python tab="Waiter"
event = await bot.wait_for(DisconnectEvent, timeout=300)
```

**Notes:** Calling `bot.close()` yourself stops the loop and may return without a
`DisconnectEvent`. A failed `connect()` also does not dispatch one. Do not rely on this event for
cleanup; use `finally: await bot.close()`.

---

## `ErrorEvent` → `on_error`

**Fires when:** an event listener raises, or a `wait_for` check raises.

| Field | Type | Description |
|---|---|---|
| `event` | `object` | The event that was being delivered. |
| `listener` | `object` | The failing listener or waiter check. |
| `exception` | `BaseException` | The exception. |

```python tab="Decorator"
@bot.event
async def on_error(event: ErrorEvent) -> None:
    print("listener failed:", event.listener, event.exception)
```

```python tab="Waiter"
event = await bot.wait_for(ErrorEvent, timeout=60)
```

**Notes:** If the failing event is itself an `ErrorEvent`, it is only logged, preventing recursion.
`EventBus.on_error` can replace the default report.

---

## `DimensionChangeEvent` → `on_dimension_change`

**Fires when:** a respawn changes the dimension id.

| Field | Type | Description |
|---|---|---|
| `dimension` | `int` | New dimension. |
| `previous` | `int \| None` | Previous dimension, if known. |

```python tab="Decorator"
@bot.event
async def on_dimension_change(event: DimensionChangeEvent) -> None:
    print(event.previous, "->", event.dimension)
```

```python tab="Waiter"
event = await bot.wait_for(DimensionChangeEvent, timeout=600)
```

**Notes:** Fires after `RespawnEvent`.

---

## `ExperienceEvent` → `on_experience`

**Fires when:** the server updates the experience bar, level or total.

| Field | Type | Description |
|---|---|---|
| `bar` | `float` | Progress toward the next level (0–1). |
| `level` | `int` | Current level. |
| `total` | `int` | Total experience points. |

```python tab="Decorator"
@bot.event
async def on_experience(event: ExperienceEvent) -> None:
    print(event.level, event.bar, event.total)
```

```python tab="Waiter"
event = await bot.wait_for(ExperienceEvent, timeout=60)
```

**Notes:** `bot.experience` mirrors the tuple `(bar, level, total)`.

## Next steps

- [Chat and players](chat.md)
- [World and entities](world.md)
- [Connection lifecycle](../../concepts/connection.md)
