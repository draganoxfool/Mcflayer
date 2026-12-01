---
description: API reference for pyflayer.automation: anti-AFK, chat triggers, gathering, combat and lobby helpers.
---

# Automation API

## What you'll learn

- The public classes and results in `pyflayer.automation`.
- Exact constructor parameters and return types.
- Which methods are safe to call while other actions run.

All helpers coordinate through `bot.actions`, `bot.events`, `bot.world`, `bot.entities` and
`bot.inventory`. They do not send packets directly.

## Import surface

```python
from pyflayer.automation import (
    AntiAFK,
    ChatAutomation,
    ChatTrigger,
    CombatResult,
    GatherResult,
    Gatherer,
    Jiggle,
    LobbyNavigator,
    LobbyResult,
    MobFarmer,
)
```

| Symbol | Module | Summary |
|---|---|---|
| `AntiAFK` | `antiafk` | Periodic idle jiggles at `Priority.IDLE`. |
| `Jiggle` | `antiafk` | One look/jump/walk action used by `AntiAFK`. |
| `ChatAutomation` | `chat` | Regex router for `ChatEvent`. |
| `ChatTrigger` | `chat` | One regex rule with `once` and `cooldown`. |
| `Gatherer` | `gather` | Find, approach and dig target blocks. |
| `GatherResult` | `gather` | Outcome of one gathering run. |
| `MobFarmer` | `combat` | Approach and attack nearby mobs. |
| `CombatResult` | `combat` | Outcome of one combat run. |
| `LobbyNavigator` | `lobby` | Server-select command plus readiness wait. |
| `LobbyResult` | `lobby` | Outcome of one lobby transfer. |

## Quick example

```python
from pyflayer.automation import AntiAFK, ChatAutomation, Gatherer

afk = AntiAFK(bot, interval=45.0)
chat = ChatAutomation(bot)

@chat.on(r"welcome,? (?P<name>\w+)")
async def welcome(event, match):
    await bot.chat(f"hi {match['name']}")

chat.start()
afk.start()

result = await Gatherer(bot, targets="iron_ore", max_blocks=16).run()
print(result.count, result.stopped)
```

## Anti-AFK

```python
AntiAFK(
    bot,
    *,
    interval=45.0,
    actions=("look", "jump", "walk"),
    priority=Priority.IDLE,
    jitter=0.2,
    rng=None,
    when=None,
)
```

| Member | Summary |
|---|---|
| `start()` | Start the background loop; raises `RuntimeError` if already running. |
| `await stop()` | Cancel and await the loop; idempotent. |
| `await run_once()` | Submit one jiggle immediately; returns whether one ran. |
| `running` | True while the loop task is alive. |
| `runs` | Number of jiggles submitted. |

`when` may be sync or async and receives the bot.

::: pyflayer.automation.antiafk

## Chat automation

```python
ChatAutomation(bot, *, ignore_self=True)
```

| Member | Summary |
|---|---|
| `on(pattern, callback=None, *, once=False, cooldown=0.0, name=None, flags=re.IGNORECASE)` | Add a rule, or return a decorator. |
| `add(pattern, callback, ...)` | Explicit-callback form. |
| `remove(trigger)` / `clear()` | Remove one or all rules. |
| `start()` / `stop()` | Subscribe or unsubscribe from `ChatEvent`. |
| `await handle(event)` | Run rules without a subscription. |
| `await wait_for_match(pattern, *, timeout=None, flags=re.IGNORECASE)` | Await the next matching line. |

::: pyflayer.automation.chat

## Gathering

```python
Gatherer(
    bot,
    *,
    targets=("coal_ore", ...),
    radius=32.0,
    max_blocks=None,
    reach=4.0,
    search_count=8,
    priority=Priority.WORK,
    on_block=None,
)
```

| Member | Summary |
|---|---|
| `await run()` | Mine until the limit, no targets, death or disconnect; returns `GatherResult`. |
| `await mine(pos)` | Approach and dig one block; raises `ActionError` or `NoPath`. |
| `next_target(*, skipped=())` | Return the nearest candidate without mining it. |

::: pyflayer.automation.gather

## Combat

```python
MobFarmer(
    bot,
    *,
    mobs=("zombie", ...),
    radius=16.0,
    attack_reach=3.2,
    max_kills=None,
    attack_interval=0.65,
    allow_players=False,
    priority=Priority.COMBAT,
    requip=None,
    max_attacks=40,
)
```

| Member | Summary |
|---|---|
| `await run()` | Fight until the limit, no targets, death or disconnect; returns `CombatResult`. |
| `await attack_nearest()` | Attack the nearest valid target once; returns it or `None`. |

::: pyflayer.automation.combat

## Lobby navigation

```python
LobbyNavigator(
    bot,
    *,
    server_command="/server {server}",
    ready_patterns=DEFAULT_READY,
    queue_patterns=DEFAULT_QUEUE,
    enqueue_command=None,
    timeout=60.0,
)
```

| Member | Summary |
|---|---|
| `await join(server, *, timeout=None)` | Send the command and wait for readiness. |
| `await wait_until_ready(server="", *, timeout=None)` | Wait without sending a command. |
| `is_ready(text)` / `is_queued(text)` | Test one chat line against the patterns. |

::: pyflayer.automation.lobby

## See also

- [Server bot automation concept](../../concepts/automation.md)
- [Actions API](actions.md)
- [Events API](events.md)
- [Bot API](bot.md)
