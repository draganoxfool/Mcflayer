---
description: The typed event bus: handler names, priorities, waiters, expected events, streams and errors.
---

# Events

## What you'll learn

- How handler names map to event classes.
- The three ways to consume events and when to use each.
- How priority, `once`, waiters and streams behave.
- Where listener exceptions go.

## The event object

Every event is a frozen dataclass with `slots=True`. You read attributes; you never mutate an event.

```python
from pyflayer.events import ChatEvent

@bot.event
async def on_chat(event: ChatEvent) -> None:
    assert isinstance(event, ChatEvent)
    print(event.message.sender, event.message.content)
```

`Event` itself provides `Event.handler_name()`, which derives `on_chat` from `ChatEvent`. The bus
uses the same derivation in reverse (`event_for_name("on_chat") is ChatEvent`).

## Handler names

| Event class | Handler name |
|---|---|
| `ConnectEvent` | `on_connect` |
| `LoginEvent` | `on_login` |
| `JoinEvent` | `on_join` |
| `SpawnEvent` | `on_spawn` |
| `ChatEvent` | `on_chat` |
| `PhysicsTickEvent` | `on_physics_tick` |
| `GoalReachedEvent` | `on_goal_reached` |

The rule: strip the `Event` suffix, lowercase, prefix `on_`. Every catalog class follows it. The
full list is in the [Event Reference](../reference/events/index.md).

## Three consumption styles

=== "Decorator (push)"

    ```python
    @bot.event
    async def on_spawn(event: SpawnEvent) -> None:
        await bot.chat("I have arrived")
    ```

    Best for ongoing behaviour. Handlers are scheduled as tasks and may overlap.

=== "Waiter (pull one)"

    ```python
    spawn = await bot.wait_for(SpawnEvent, timeout=30)
    ```

    Best for scripts. The waiter is registered **synchronously** when `wait_for` is called, so an
    event dispatched immediately afterwards is not missed.

=== "Stream (pull many)"

    ```python
    async with bot.events.stream(ChatEvent, maxsize=64) as stream:
        async for event in stream:
            await slow_processing(event.message.content)
    ```

    Best when the consumer is slower than the producer. The queue is bounded; when it is full the
    oldest event is dropped and `stream.dropped` increments.

## Expected events: avoid the race

A common race is "start the action, then wait for its event". If the event arrives before the
waiter exists, it is lost. `expect()` registers the waiter before the action runs:

```python
async with bot.expect(GoalReachedEvent, timeout=60) as expectation:
    handle = bot.actions.goto(target)
    reached = await expectation
await handle
```

`bot.expect()` returns an `Expectation`, an async context manager that is also awaitable inside the
context. Registering inside the `async with` happens synchronously on entry.

## Priority, once and owners

```python
subscription = bot.events.subscribe(
    ChatEvent,
    handler,
    priority=10,     # higher runs first; internal hooks use >= 1000
    once=True,       # auto-unsubscribe after the first delivery
    owner=cog,       # enables bulk removal
)
bot.events.unsubscribe(subscription)
bot.events.unsubscribe_owner(cog)
```

Ordering:

1. Subscriptions with `priority >= 1000` (internal state hooks) run first.
2. Waiters are resolved.
3. Remaining subscriptions run, in registration order within the same priority.

`dispatch()` never raises into the caller. A handler that raises is reported through `ErrorEvent`;
a synchronous handler runs inline, an async handler is scheduled.

## Listener errors

```python
@bot.event
async def on_error(event: ErrorEvent) -> None:
    print("listener failed:", event.listener, event.exception)
```

`ErrorEvent` carries the event that was being delivered, the listener and the exception.
`EventBus.on_error` can be set for a custom sink. If the failing event is itself an `ErrorEvent`,
the error is only logged, preventing an infinite loop.

## Waiting for a condition

`check` is a predicate over the event. It is called synchronously; exceptions propagate to the
waiter.

```python
event = await bot.wait_for(
    ChatEvent,
    check=lambda e: e.message.sender == "Admin" and "restart" in e.message.content,
    timeout=120,
)
```

Only the first matching event resolves the waiter. Other waiters for the same event continue to
wait independently.

## Event payload shape

Some events carry nested objects rather than primitives:

| Event | Nested payload |
|---|---|
| `ChatEvent` | `ChatMessage` (`content`, `sender`, `position`, `is_whisper`, `component`) |
| `ChunkLoadEvent` | `pos` (`ChunkPos`), counts |
| `BlockUpdateEvent` | `pos` (`BlockPos`), new and old state ids |
| `EntitySpawnEvent` / `EntityMoveEvent` / `EntityGoneEvent` | `entity` (`Entity`) |
| `PathStartedEvent` | `goal`, `complete`, `length` |

The per-event reference has an exact payload table for every class.

## A minimal logger

```python
from pyflayer.events import Event

def log_all(bot) -> None:
    async def handler(event: Event) -> None:
        print(type(event).__name__, event)

    # The bus is type-based; subscribing to Event receives every event.
    bot.events.subscribe(Event, handler)
```

Subscribing to the base `Event` class catches all events, including cluster and blackboard events
when you share a bus.

## Gotchas

!!! warning "Handlers may outlive the event"
    Async handlers are tasks. `bot.close()` cancels bus tasks via `EventBus.aclose()` during
    shutdown; your own detached tasks are not tracked. Track and cancel them yourself.

!!! warning "Sync handlers run inline"
    A synchronous handler blocks dispatch. Keep sync handlers trivial (append to a list, set a
    flag); do I/O in async handlers.

## Next steps

- [Event Reference](../reference/events/index.md) — every event with payloads and firing rules.
- [World state](world.md) — the events produced by chunks and entities.
- [Actions](pathfinding-actions.md) — action and path events.
