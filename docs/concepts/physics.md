---
description: Deterministic 1.8 player physics, the 20 TPS driver, controls, and movement packet reconciliation.
---

# Physics and movement

## What you'll learn

- How the 20 TPS simulation relates to movement packets.
- How to set movement and look input, and when not to.
- What `PhysicsTickEvent`, `on_ground` and teleport confirmation mean.
- How the swarm's shared tick driver changes ownership.

## The tick model

Minecraft's game loop is 20 ticks per second, one every 50 ms. mcflayer reproduces that cadence:

```mermaid
sequenceDiagram
    participant Driver as TickDriver
    participant Physics as PhysicsEngine
    participant World
    participant Movement as MovementTracker
    participant Server
    Driver->>Physics: step(state, controls, world)
    Physics->>World: collision queries
    World-->>Physics: boxes
    Physics-->>Driver: new PlayerState
    Driver->>Movement: observe(position, yaw, pitch, on_ground)
    Movement-->>Server: position / look packet (or silence)
    Driver->>Driver: PhysicsTickEvent
```

| Piece | Job |
|---|---|
| `PhysicsEngine` | Advances `PlayerState` by one tick (gravity, friction, collision). |
| `ControlState` | The input sampled for the tick (forward, strafe, jump, sneak, sprint, yaw, pitch). |
| `TickDriver` | Calls the tick callback on absolute deadlines and records jitter/TPS. |
| `MovementTracker` | Chooses the smallest valid movement packet and reconciles server corrections. |

## Controls

```python
bot.set_movement(forward=1.0)                 # walk forward
bot.set_movement(forward=1.0, sprint=True)    # sprint
bot.set_movement(strafe=-0.5, sneak=True)     # strafe left, sneaking
bot.look(yaw=90.0)                            # face east
bot.jump()                                    # one jump on the next tick
bot.stop_movement()                           # clear input, keep look
```

`set_movement` stores input; it does not move the bot instantly. The next tick applies it. Values are
clamped to `[-1, 1]`; diagonal input is normalised by the engine.

!!! warning "One writer"
    `set_movement`/`look`/`jump` are the **raw** control surface. If an action or another task is
    also writing controls, they will fight and the bot will jitter. Use `bot.actions` for cooperative
    movement; see [Pathfinding and actions](pathfinding-actions.md).

## Player state

```python
state = bot.physics_state        # PlayerState | None before spawn
print(state.position, state.velocity, state.on_ground, state.sprinting)

if bot.position is not None:
    print(bot.position, bot.on_ground, bot.yaw, bot.pitch)
```

`PlayerState` holds position, velocity, yaw, pitch, ground/fluid/ladder flags. `player_state.box()`
and `eye_position()` provide the hitbox and eye vector.

`bot.state` is an immutable `BotState` snapshot for logging:

```python
print(bot.state)
# BotState(username='Steve', position=Vec3(...), health=20.0, ...)
```

## Ticks and events

```python
@bot.event
async def on_physics_tick(event: PhysicsTickEvent) -> None:
    print(event.tick, event.position, event.on_ground)
```

`PhysicsTickEvent` fires after the tick's movement packet is sent. `event.tick` comes from the
driver's counter, which is useful for `tasks.loop(ticks=...)`.

The driver skips ticks when the bot is not spawned, is dead, or the current chunk is unloaded. It
also pauses one tick to confirm a server teleport.

## Teleport confirmation

When the server sends a position packet, the client must confirm it before normal movement resumes.
1.8 confirms by echoing the position; 1.9+ uses a teleport id. The bot handles this through
`teleport_confirm_supported` and `MovementTracker.confirm()`. You normally do not need to do
anything, but do not spoof position packets around a teleport.

## The tick driver

`TickDriver` runs a callback on absolute deadlines and compensates for drift:

```python
from pyflayer.physics import TickDriver

driver = TickDriver()

async def on_tick(tick: int) -> None:
    ...

# Runs until driver.stop() or the task is cancelled:
await driver.run(on_tick)
```

| Property | Meaning |
|---|---|
| `interval` | Seconds between ticks (normally 0.05). |
| `jitter_ms` | Mean absolute deviation from the deadline. |
| `jitter_p99_ms` | 99th percentile deviation. |
| `measured_tps` | Ticks per second since `run()` started. |

## Single-bot versus swarm ownership

By default a bot starts its own driver after spawn. If you pass `tick_driver=` to `Bot`, the bot does
**not** start a loop; the owner must call `await bot.physics_tick(tick)` for every driver tick. This
is how `BotCluster` spreads many bots across a few driver groups while keeping each callback inside
the 50 ms budget.

```python
# Manual ownership
driver = TickDriver()
bot = Bot("Steve", host="127.0.0.1", tick_driver=driver)

async def tick(t: int) -> None:
    await bot.physics_tick(t)

await bot.connect()
await bot.wait_for(SpawnEvent)
await driver.run(tick)
```

## Reading and setting state safely

- Read `bot.position` after `SpawnEvent`.
- Treat `bot.physics_state` as `None` until then.
- Do not assign `bot.position` yourself; the physics loop and server corrections own it.
- Use `bot.actions` or `set_movement` rather than sending movement packets directly.

## Gotchas

| Symptom | Likely cause |
|---|---|
| Bot never moves | No spawn yet, dead, or chunk unloaded. |
| Bot walks into walls | `look` yaw is wrong; movement is relative to yaw. |
| Rubber-banding | Sending movement faster than 20 TPS or fighting server corrections. |
| No `PhysicsTickEvent` | Physics loop did not start (no spawn) or a shared driver is not being run. |
| Stuck after teleport | You sent movement during the confirmation tick. |

## Next steps

- [World state](world.md) — what collision reads.
- [Pathfinding and actions](pathfinding-actions.md) — higher-level movement.
- [Physics API](../reference/api/physics.md) — constants and method signatures.
