---
description: API reference for physics constants, PlayerState, ControlState, the engine, collision and the tick driver.
---

# Physics API

## What you'll learn

- The constants that define 1.8 movement.
- `PlayerState`, `ControlState` and `Medium` fields.
- The engine, swept collision and tick driver signatures.

## Constants

| Constant | Meaning |
|---|---|
| `GRAVITY` | Downward acceleration per tick. |
| `JUMP_VELOCITY` | Initial upward velocity for a jump. |
| `PLAYER_SPEED` | Base horizontal speed. |
| `PLAYER_WIDTH` | Hitbox width. |
| `PLAYER_HEIGHT` | Hitbox height. |
| `PLAYER_EYE_HEIGHT` | Eye offset from feet. |
| `STEP_HEIGHT` | Maximum auto-step height. |

```python
from pyflayer.physics import GRAVITY, JUMP_VELOCITY, PLAYER_HEIGHT
print(GRAVITY, JUMP_VELOCITY, PLAYER_HEIGHT)
```

## `PlayerState`

A mutable simulation state.

| Field | Type | Meaning |
|---|---|---|
| `position` | `Vec3` | Feet position. |
| `velocity` | `Vec3` | Velocity per tick. |
| `yaw`, `pitch` | `float` | Look direction. |
| `on_ground` | `bool` | Ground contact. |
| `sprinting`, `sneaking` | `bool` | Flags. |
| `in_water`, `in_lava`, `in_web`, `on_ladder` | `bool` | Medium flags. |

Properties: `box()` (player `AABB`), `eye_position()`.

## `ControlState`

Input sampled for one tick: `forward`, `strafe` (floats), `jump`, `sneak`, `sprint` (bools),
`yaw`, `pitch` (floats). `replace(controls, ...)` is used internally for one-tick overrides.

## `PhysicsEngine`

`PhysicsEngine().step(state, controls, world) -> PlayerState` advances one 20 TPS tick using
version-independent 1.8 constants.

```python
from pyflayer.physics import ControlState, PhysicsEngine, PlayerState
from pyflayer.models import Vec3

engine = PhysicsEngine()
state = PlayerState(Vec3(0, 70, 0))
controls = ControlState(forward=1.0, yaw=0.0)
state = engine.step(state, controls, bot.world)
```

The `world` argument is any reader with `block_state_id_or`, `is_loaded`, `min_y`, `height` and
collision lookup through the world facade.

## `move_box` and `MoveResult`

`move_box(box, delta, world, *, step_height=STEP_HEIGHT, can_step=True) -> MoveResult` resolves a
swept move axis by axis.

`MoveResult`: `box` (final AABB), `delta` (applied movement), `hit_x`, `hit_y`, `hit_z`, `on_ground`.

```python
from pyflayer.models import AABB, Vec3
from pyflayer.physics import move_box

player = AABB.from_center(Vec3(0.5, 64, 0.5), half_width=0.3, height=1.8)
result = move_box(player, Vec3(0.1, -0.08, 0.0), bot.world)
print(result.delta, result.on_ground)
```

## `Medium` and `sample_medium`

`sample_medium(world, position, *, on_ground) -> Medium` samples water/lava/web/ladder and friction
at a position. `Medium` fields: `in_water`, `in_lava`, `in_web`, `on_ladder`, `slipperiness`,
`speed_multiplier`.

## `TickDriver`

`TickDriver(clock, *, tps=20, max_catch_up=2)` runs a callback on absolute deadlines.

| Member | Summary |
|---|---|
| `await run(callback)` | Call `callback(tick_number)` until stopped or cancelled. |
| `stop()` | Exit after the current callback. |
| `interval` | Seconds between ticks. |
| `jitter_ms`, `jitter_p99_ms` | Timing deviation. |
| `measured_tps` | Ticks per second since `run()` started. |

```python
from pyflayer._internal.clock import MonotonicClock
from pyflayer.physics import TickDriver

driver = TickDriver(MonotonicClock())
async def callback(tick: int) -> None: ...
await driver.run(callback)
```

**Gotchas:** `run()` uses the injected clock. With a `FakeClock`, you must advance time for ticks to
occur. The driver does not catch callback exceptions; the bot's wrapper handles `ConnectionClosed`
and logs other failures.

## Exhaustive reference

::: pyflayer.physics.state

::: pyflayer.physics.controls

::: pyflayer.physics.engine

::: pyflayer.physics.collision

::: pyflayer.physics.media

::: pyflayer.physics.tick

## Next steps

- [Concepts: physics and movement](../../concepts/physics.md)
- [Bot movement methods](bot.md#movement-methods)
- [World API](world.md)
