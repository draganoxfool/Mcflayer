---
description: API reference for the Bot class, its state snapshot, player info and chat helpers.
---

# Bot API

## What you'll learn

- Every public `Bot` method and the lifecycle it belongs to.
- The writable attributes and how fresh each one is.
- The exact signatures for inventory, interaction and movement helpers.

## Reading this page

Each entry follows the same template: a summary, when to use it, parameters, return value, raised
exceptions, gotchas and an example. Method signatures come from the source; defaults are exact.

The exhaustive docstring renderer at the bottom of the page lists every public member, including any
added after this page was written.

## `Bot`

`pyflayer.Bot` / `pyflayer.bot.Bot` is the composition root for one connected player.

```python
from pyflayer import Bot

bot = Bot("Steve", host="127.0.0.1", version="1.8.9")
```

### Constructor

```python
Bot(
    username=None,
    *,
    host="",
    port=25565,
    version="1.8.9",
    auth=None,
    clock=None,
    use_srv=True,
    auto_respawn=True,
    reconnect=False,
    max_backoff=30.0,
    join_timeout=20.0,
    world=None,
    tick_driver=None,
)
```

| Parameter | Type | Default | Description |
|---|---|---|---|
| `username` | `str \| None` | `None` | Offline username; auth may override the session name. |
| `host` | `str` | `""` | Server hostname (required before `connect()`). |
| `port` | `int` | `25565` | Server port. |
| `version` | `str` | `"1.8.9"` | Data/protocol version loaded at construction. |
| `auth` | `AuthProvider \| None` | `None` | Authentication provider. |
| `clock` | `Clock \| None` | `None` | Injected clock; defaults to `MonotonicClock`. |
| `use_srv` | `bool` | `True` | Resolve SRV records. |
| `auto_respawn` | `bool` | `True` | Send the respawn command on death. |
| `reconnect` | `bool` | `False` | Let `run()` reconnect with backoff. |
| `max_backoff` | `float` | `30.0` | Reconnect delay cap, seconds. |
| `join_timeout` | `float` | `20.0` | Join Game timeout, seconds. |
| `world` | `World \| None` | `None` | Injected world (swarm shared world). |
| `tick_driver` | `TickDriver \| None` | `None` | Injected driver; disables the bot-owned loop. |

**Raises:** `UnsupportedVersion` (via `McData.load`) when the version has no data.

### Properties

| Property | Type | Meaning | Freshness |
|---|---|---|---|
| `connected` | `bool` | Client exists and is connected. | Immediate. |
| `closed` | `bool` | `close()` or a terminal kick applied. | Immediate. |
| `state` | `BotState` | Snapshot of mutable player state. | Built on access. |
| `on_ground` | `bool` | Last tick ended on the ground. | Per tick. |
| `teleport_confirm_supported` | `bool` | Version uses a teleport id (1.9+). | Constant per version. |

### Writable attributes

| Attribute | Type | Read/write | Description | Freshness |
|---|---|---|---|---|
| `username` | `str` | RW | Login name. | Set at login. |
| `uuid` | `str \| None` | R after login | Account UUID. | Login. |
| `entity_id` | `int \| None` | R after join | Server entity id. | Join. |
| `position` | `Vec3 \| None` | R after spawn | Player feet position. | Every tick / server correction. |
| `spawn_position` | `BlockPos \| None` | R | Compass/spawn block from the server. | Spawn-position packet. |
| `yaw` / `pitch` | `float` | R | Look direction in degrees. | Tick / server correction. |
| `health` | `float` | R | 0–20. | Health packet. |
| `food` | `int` | R | 0–20. | Health packet. |
| `saturation` | `float` | R | Saturation. | Health packet. |
| `game_mode` | `int \| None` | R | Vanilla game mode. | Join / game-state change. |
| `dimension` | `int \| None` | R | Current dimension id. | Join / respawn. |
| `dead` | `bool` | R | Death state. | Health/respawn. |
| `joined` | `bool` | R | Join Game handled. | Join / close. |
| `spawned` | `bool` | R | Position received. | Spawn / respawn. |
| `players` | `dict[str, PlayerInfo]` | R* | Tab list keyed by UUID. | Player-info packets. |
| `experience` | `tuple[float, int, int]` | R | `(bar, level, total)`. | Experience packet. |
| `attributes` | `dict[str, float]` | R | Entity attribute map. | Attributes packet. |
| `kick_reason` | `ChatComponent \| None` | R | Last kick reason. | Kick. |
| `world` | `World` | R* | World state. | Chunks/updates. |
| `entities` | `EntityTracker` | R* | Visible entities. | Entity packets. |
| `inventory` | `Inventory` | R* | Windows and cursor. | Window packets. |
| `events` | `EventBus` | R* | Event bus. | Live. |
| `scheduler` | `ActionScheduler` | R* | Action arbitration. | Live. |
| `actions` | `ActionFacade` | R* | High-level actions. | Live. |
| `survival` | `SurvivalMonitor` | R* | Low-health eating. | Live. |
| `physics` | `PhysicsEngine` | R* | Physics engine. | Constant. |
| `physics_state` | `PlayerState \| None` | R | Simulation state. | Per tick. |
| `controls` | `ControlState` | R* | Next-tick input. | Per tick. |
| `movement` | `MovementTracker` | R* | Packet selection. | Per tick. |
| `tick_driver` | `TickDriver \| None` | R | Active driver. | Spawn/close. |

`R*` means "read it, but mutate it through its own methods". Assigning a new object over these
attributes is unsupported and will desynchronise the bot.

## Lifecycle methods

### `await bot.connect(*, host=None, port=None)`

Opens the connection, logs in, waits for Join Game and returns the `JoinEvent`. Resets per-session
state first.

| Param | Type | Default | Description |
|---|---|---|---|
| `host` | `str \| None` | `None` | Override the constructor host. |
| `port` | `int \| None` | `None` | Override the constructor port. |

**Returns:** `JoinEvent`.
**Raises:** `ValueError` (no host), `TimeoutError`, `KickedError`, `LoginRejected`, `AuthError`,
`ConnectionClosed`, `ProtocolError`, `UnsupportedVersion`.

```python
join = await bot.connect()
print(join.entity_id, join.dimension)
```

### `await bot.wait_until_ready()`

Waits for the internal ready event, set when Join Game is handled. Equivalent to waiting for
`JoinEvent` but without returning it.

### `await bot.run()`

Reads and handles packets until disconnected. With `reconnect=True`, retries with exponential
backoff. Requires a prior `connect()` (`AssertionError` otherwise). Re-raises `KickedError`.

### `await bot.close()`

Cancels actions, stops survival and physics, closes the client and marks the bot closed. Idempotent.

### Async context manager

`async with Bot(...) as bot:` calls `connect()` on entry and `close()` on exit.

## Chat methods

### `await bot.chat(message)`

Sends public chat, splitting at 256 characters and obeying the outbound rate limiter. A leading `/`
is sent as a server command.

**Raises:** `ConnectionClosed` when not connected.

### `await bot.send_command(command)`

Adds a leading `/` when missing and sends the text as one unsplit command.

```python
await bot.chat("hello")
await bot.send_command("help")
```

## Inventory and interaction methods

| Method | Signature | Returns |
|---|---|---|
| `select_hotbar` | `await (slot: int)` | `None` |
| `click_slot` | `await (slot, *, button=0, mode=ClickMode.LEFT, window_id=0, item=None)` | action number |
| `shift_click_slot` | `await (slot, *, button=0, window_id=0)` | action number |
| `drop_slot` | `await (slot, *, all=False, window_id=0)` | action number |
| `close_window` | `await (window_id=0)` | `None` |
| `swing_arm` | `await ()` | `None` |
| `use_item` | `await ()` | `None` |
| `place_block` | `await (pos, *, face=Face.UP, cursor=(8,8,8))` | `None` |
| `start_digging` | `await (pos, *, face=Face.UP)` | `None` |
| `finish_digging` | `await (pos, *, face=Face.UP)` | `None` |
| `cancel_digging` | `await (pos, *, face=Face.UP)` | `None` |
| `break_block` | `await (pos, *, face=Face.UP, delay=0.0)` | `None` |

```python
from pyflayer.models import BlockPos

await bot.select_hotbar(0)
await bot.place_block(BlockPos(10, 64, 10))
await bot.break_block(BlockPos(10, 64, 11), delay=0.5)
```

These are raw packet senders. Prefer `bot.actions.dig/place/equip` when other code may be moving or
clicking at the same time.

## Movement methods

| Method | Signature | Effect |
|---|---|---|
| `set_movement` | `(forward=0.0, strafe=0.0, *, sprint=False, sneak=False)` | Store next-tick input. |
| `stop_movement` | `()` | Clear input, keep look. |
| `look` | `(*, yaw=None, pitch=None)` | Set next-tick look. |
| `jump` | `()` | Request one jump. |
| `physics_tick` | `await (tick=0)` | Advance one tick (manual driver mode). |

```python
bot.look(yaw=90.0)
bot.set_movement(forward=1.0, sprint=True)
await asyncio.sleep(1)
bot.stop_movement()
```

## Respawn

### `await bot.respawn()`

Sends `client_command(perform_respawn)`. Called automatically on death when `auto_respawn=True`.

## Events and queries

| Method | Signature | Returns |
|---|---|---|
| `event` | `(coro)` decorator | the same function |
| `wait_for` | `await (event, *, check=None, timeout=None)` | the event |
| `expect` | `(event, *, check=None, timeout=None)` | `Expectation` |
| `find_blocks` | `(matching, *, within=32.0, count=1)` | `list[BlockPos]` |

```python
from pyflayer.events import ChatEvent

@bot.event
async def on_chat(event: ChatEvent) -> None: ...

spawn = await bot.wait_for(SpawnEvent, timeout=30)
ores = bot.find_blocks("diamond_ore", within=16, count=3)
```

## `BotState`

An immutable snapshot of the mutable player state, returned by `bot.state`.

Fields: `username`, `uuid`, `entity_id`, `position`, `yaw`, `pitch`, `health`, `food`, `saturation`,
`game_mode`, `dimension`, `dead`.

```python
snap = bot.state
print(snap.username, snap.position, snap.health, snap.dead)
```

## `PlayerInfo`

One tab-list entry: `uuid`, `name`, `ping`, `game_mode`, `display_name`.

```python
for info in bot.players.values():
    print(info.name, info.ping)
```

## Chat helpers (`pyflayer.bot.chat`)

| Symbol | Summary |
|---|---|
| `parse_chat_json(raw, position=0)` | Parse a 1.8 chat payload into `ChatMessage`. |
| `split_message(message, *, limit=256)` | Split without breaking UTF-8 characters. |
| `ChatQueue.send(message, *, allow_commands=False)` | Rate-limit, split and send. |
| `MAX_CHAT_CHARS` | 256. |
| `TRANSLATIONS` | English templates for common translation keys. |

```python
from pyflayer.bot.chat import parse_chat_json

msg = parse_chat_json('{"translate":"chat.type.text","with":[{"text":"Steve"},{"text":"hi"}]}')
print(msg.sender, msg.content)
```

## Gotchas

!!! warning "Join is not spawn"
    `connect()` returns before `bot.position` exists. Wait for `SpawnEvent`.

!!! warning "Do not assign internals"
    Replacing `bot.world`, `bot.entities` or `bot.events` after construction desynchronises packet
    handlers. Use the provided methods.

## Exhaustive reference

::: pyflayer.bot.bot

::: pyflayer.bot.chat

::: pyflayer.bot.inventory

::: pyflayer.bot.movement

::: pyflayer.bot.windows

::: pyflayer.bot.interactions

## Next steps

- [Events API](events.md) — the bus and event classes.
- [Actions API](actions.md) — scheduled movement and interaction.
- [Connection lifecycle](../../concepts/connection.md) — when to call what.
