---
description: API reference for EventBus, Event, Subscription, Expectation and every catalog event.
---

# Events API

## What you'll learn

- The exact `EventBus` surface for subscribing, waiting, expecting and streaming.
- How `Event.handler_name()` and `event_for_name()` relate.
- Where the catalog classes live.

## `EventBus`

`pyflayer.events.EventBus(clock=...)` is a typed bus with priority ordering, waiters and streams.
Every `Bot` owns one at `bot.events`.

| Member | Signature | Summary |
|---|---|---|
| `subscribe` | `(event, listener, *, priority=0, once=False, owner=None) -> Subscription` | Register a listener. |
| `unsubscribe` | `(subscription) -> None` | Remove one subscription; unknown ids are ignored. |
| `unsubscribe_owner` | `(owner) -> int` | Remove everything registered by an owner. |
| `has_listeners` | `(event) -> bool` | Whether any listener is registered. |
| `subscription_count` | property `int` | Live subscriptions. |
| `task_count` | property `int` | Listener tasks still running. |
| `dispatch` | `(event) -> None` | Deliver now; never raises into the caller. |
| `wait_for` | `await (event, *, check=None, timeout=None)` | Next matching event. |
| `expect` | `(event, *, check=None, timeout=None) -> Expectation` | Register a waiter before an action. |
| `stream` | `(event, *, maxsize=256) -> _EventStream` | Lazy bounded stream. |
| `aclose` | `await ()` | Cancel tasks, clear subscriptions and waiters. |

```python
from pyflayer.events import ChatEvent

sub = bot.events.subscribe(ChatEvent, handler, priority=5, once=True)
bot.events.unsubscribe(sub)

async with bot.events.stream(ChatEvent, maxsize=32) as stream:
    async for event in stream:
        ...
```

**Raises:** `wait_for` raises `TimeoutError` when the injected clock reaches the deadline. A check
exception is delivered to the waiter.

**Notes:** `dispatch()` orders internal hooks (`priority >= 1000`) first, then waiters, then user
listeners. Subscription identity is the returned `Subscription`, not the callable.

## `Subscription`

Fields: `event` (type), `listener` (callable), `priority` (int), `once` (bool), `owner` (object or
`None`), `id` (int), `active` (bool). Treat it as a handle.

## `Expectation`

Returned by `expect()`. It is an async context manager and is awaitable **inside** the context:

```python
async with bot.expect(GoalReachedEvent, timeout=60) as exp:
    handle = bot.actions.goto(target)
    reached = await exp
await handle
```

Registration happens synchronously on `__aenter__`, eliminating the "event fired before I waited"
race.

## `Event` base

| Member | Summary |
|---|---|
| `Event.handler_name()` | Classmethod returning `on_<name>`. |
| `event_name(class_name)` | Derive a handler name from a class name. |
| `event_for_name(name)` | Resolve `on_chat` to `ChatEvent`; raises `KeyError` for unknown names. |
| `EVENT_CATALOG` | Mapping of event classes. |

```python
from pyflayer.events import ChatEvent, event_for_name

assert ChatEvent.handler_name() == "on_chat"
assert event_for_name("on_chat") is ChatEvent
```

## Catalog events

Every payload and firing rule is documented in the [Event Reference](../events/index.md). The
renderer below lists the exact class fields from source.

::: pyflayer.events.bus

::: pyflayer.events.base

::: pyflayer.events.catalog

## Gotchas

!!! warning "Type-based matching"
    A listener registered for a base class receives subclasses. Registering for `Event` receives
    every event on that bus; use a narrower class in production.

!!! warning "No replay"
    Subscriptions and waiters only see future events. Register before triggering the action.

## Next steps

- [Event Reference](../events/index.md) — payload tables per event.
- [Bot API](bot.md) — `bot.event`, `bot.wait_for`, `bot.expect`.
- [Concepts: events](../../concepts/events.md) — the delivery model.
