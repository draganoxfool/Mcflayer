---
description: Server-bot helpers for anti-AFK, chat triggers, gathering, mob farming and lobby navigation.
---

# Server bot automation

## What you'll learn

- Which high-level helpers ship in `pyflayer.automation` and what each one owns.
- How to keep a session alive on idle-kick servers without fighting other actions.
- How to react to plugin chat messages with regex triggers, cooldowns and one-shot rules.
- How to mine resources, fight nearby mobs and navigate proxy lobbies.
- How these helpers compose with the scheduler, events and your own commands.

!!! warning "Verified target"
    The library and these helpers target **Minecraft Java Edition 1.8.9 (protocol 47)**. The
    helpers are written against the public bot API and have automated tests, but live behaviour on
    specific server networks (custom anti-cheat, GUI server selectors, captcha plugins) is not
    verified. Treat them as building blocks, not server-specific guarantees.

`pyflayer.automation` is a thin coordination layer. It never sends movement packets directly; it
submits actions to `bot.actions`, listens to the event bus, and reads world state. That means
survival, your commands and the helpers all share one scheduler and respect priorities.

```mermaid
flowchart LR
    A[Chat / world events] --> B[Automation helper]
    B --> C[bot.actions scheduler]
    C --> D[Movement, look, hands, window]
    D --> E[Server]
    B -. reads .-> F[bot.world / bot.entities / bot.inventory]
```

| Helper | Job | Typical trigger |
|---|---|---|
| `AntiAFK` | Tiny look/jump/walk actions on an interval. | Idle-kick servers. |
| `ChatAutomation` | Regex rules over `ChatEvent`. | Welcome text, captcha prompts, queue notices. |
| `Gatherer` | Find target blocks, walk into reach, dig. | Mining trips. |
| `MobFarmer` | Select nearby mobs, approach, attack. | Simple grinders. |
| `LobbyNavigator` | Send a server command and wait for a ready line. | Proxy networks and queues. |

## Anti-AFK

`AntiAFK` cycles one-shot actions at `Priority.IDLE`. If pathfinding, mining or combat already owns
movement or look, the jiggle is skipped instead of preempting work.

```python
from pyflayer.automation import AntiAFK

afk = AntiAFK(
    bot,
    interval=45.0,          # base seconds between jiggles
    actions=("look", "jump"),
    jitter=0.2,             # ±20% so the pattern is not exact
    when=lambda b: b.connected and not b.dead,
)
afk.start()
...
await afk.stop()
```

| Member | Type | Meaning |
|---|---|---|
| `interval` | `float` | Base delay in seconds; must be positive. |
| `actions` | `Iterable[Literal["look", "jump", "walk"]]` | Kinds to cycle. |
| `priority` | `Priority` | Defaults to `Priority.IDLE`. |
| `jitter` | `float` | Fraction of the interval added randomly. |
| `rng` | `random.Random \| None` | Inject a seeded source for deterministic tests. |
| `when` | sync or async callable | Return false to skip this jiggle. |
| `running` | `bool` (read-only) | True while the background loop is alive. |
| `runs` | `int` (read-only) | Successful jiggles submitted. |

Use it as an async context manager if you prefer:

```python
async with AntiAFK(bot, interval=60.0):
    await bot.run()
```

**Gotchas**

- `start()` needs a running event loop and raises `RuntimeError` if already running.
- A jiggle can be skipped when another action holds the resources; this is normal.
- Anti-AFK is not a substitute for server-specific AFK checks that inspect chat or inventory.

## Chat automation

`ChatAutomation` subscribes to `ChatEvent` and routes message content to regex callbacks. Callbacks
receive `(event, match)` and may be sync or async.

```python
from pyflayer.automation import ChatAutomation

chat = ChatAutomation(bot, ignore_self=True)
chat.start()

@chat.on(r"welcome,? (?P<name>\w+)")
async def welcome(event, match):
    await bot.chat(f"hi {match['name']}")

@chat.on(r"captcha[:\s]+(?P<code>\w+)", once=True)
async def solve(event, match):
    await bot.chat(match["code"])

@chat.on(r"queue|position \d+", cooldown=10.0)
async def queue(event, match):
    print(event.message.content)
```

| Parameter | Meaning |
|---|---|
| `pattern` | String or compiled regex, searched case-insensitively by default. |
| `callback` | `callback(event, match)`; omit to use the decorator form. |
| `once` | Remove the rule after its first match. |
| `cooldown` | Minimum seconds between matches for this rule. |
| `name` | Diagnostic name; defaults to the pattern text. |

Other useful members:

| Member | Summary |
|---|---|
| `add(pattern, callback, ...)` | Explicit-callback form of `on`. |
| `remove(trigger)` | Remove one rule; unknown rules are ignored. |
| `clear()` | Remove every rule. |
| `stop()` | Unsubscribe from `ChatEvent`. |
| `handle(event)` | Run the rules for an event without a subscription (tests). |
| `wait_for_match(pattern, timeout=None)` | Await the next matching chat line and return the `re.Match`. |

```python
match = await chat.wait_for_match(r"connected to (?P<server>\w+)", timeout=30.0)
print(match["server"])
```

**Gotchas**

- Rules run in registration order and async callbacks are awaited, so a slow callback delays later
  rules. Keep callbacks quick and hand long work to a task.
- `ignore_self=True` compares the sender with `bot.username`; server messages with no sender are
  always processed.
- Regex rules are text matching only. A server that sends GUI menus instead of chat will not be
  handled.

## Resource gathering

`Gatherer` asks `bot.find_blocks` for candidates, walks into reach with `GoalGetToBlock`, and digs
with the action scheduler.

```python
from pyflayer.automation import Gatherer

miner = Gatherer(
    bot,
    targets=("coal_ore", "iron_ore", "diamond_ore"),
    radius=32.0,
    max_blocks=64,
    reach=4.0,
    on_block=lambda pos: print("mined", pos),
)
result = await miner.run()
print(result.count, result.stopped)
```

| Parameter | Meaning |
|---|---|
| `targets` | Block names; a single string is accepted. |
| `radius` | Search radius passed to `find_blocks`. |
| `max_blocks` | Stop after N blocks; `None` runs until no targets remain. |
| `reach` | Distance at which a block is dug directly; farther blocks are approached first. |
| `search_count` | Candidates requested per target name per scan. |
| `priority` | Scheduler priority, default `Priority.WORK`. |
| `on_block` | Sync or async callback after each successful dig. |

`run()` returns a `GatherResult`:

| Field | Type | Meaning |
|---|---|---|
| `mined` | `tuple[BlockPos, ...]` | Blocks that were dug. |
| `skipped` | `tuple[BlockPos, ...]` | Unreachable or failed targets. |
| `stopped` | `str` | `"limit"`, `"no_targets"`, `"dead"` or `"disconnected"`. |
| `count` | `int` (property) | `len(mined)`. |

**Gotchas**

- `find_blocks` only sees loaded chunks. Wait for `ChunkLoadEvent`/`SpawnEvent` before starting.
- Unreachable blocks are recorded in `skipped`; the run continues rather than raising.
- Digging is survival-aware (`Dig` checks hardness and reach) but does not choose tools. Equip the
  right tool first if your server enforces it.

## Combat and mob farming

`MobFarmer` picks the nearest tracked mob in range, approaches to attack reach, and attacks with
`Priority.COMBAT`. Players are ignored unless `allow_players=True`.

```python
from pyflayer.automation import MobFarmer

farmer = MobFarmer(
    bot,
    mobs=("zombie", "skeleton", "spider"),
    radius=16.0,
    attack_reach=3.2,
    max_kills=20,
    requip="iron_sword",
)
result = await farmer.run()
print(result.kills, result.attacks, result.stopped)
```

| Parameter | Meaning |
|---|---|
| `mobs` | Entity type names; a single string is accepted. |
| `radius` | Search radius in blocks. |
| `attack_reach` | Maximum attack distance. |
| `max_kills` | Stop after N kills; `None` runs until no targets remain. |
| `attack_interval` | Seconds between swings (1.8 cooldown is about 0.6 s). |
| `allow_players` | Also attack players; off by default. |
| `requip` | Optional item name equipped once before fighting. |
| `max_attacks` | Give up on one target after this many swings. |

`CombatResult` contains `kills`, `attacks`, `stopped` and the `targets` entity ids that were engaged.
`await farmer.attack_nearest()` performs a single attack and returns the entity or `None`.

**Gotchas**

- The farmer does not eat, dodge or flee. Add a survival policy or a command that preempts it.
- A target that survives `max_attacks` swings is ignored for the rest of the run.
- Entity names come from the loaded version data; verify the names your version uses.

## Lobby and proxy navigation

`LobbyNavigator` sends a configurable command and waits for a configurable ready line. It can resend
an enqueue command when it sees a queue notice.

```python
from pyflayer.automation import LobbyNavigator

nav = LobbyNavigator(
    bot,
    server_command="/server {server}",
    enqueue_command="/queue",
    timeout=90.0,
)
result = await nav.join("skyblock")
if not result.joined:
    print("did not join:", result.reason, result.messages)
```

| Parameter | Meaning |
|---|---|
| `server_command` | Must contain `{server}`; the leading slash is optional. |
| `ready_patterns` | Regexes that mean the transfer succeeded. |
| `queue_patterns` | Regexes that mean the bot is queued. |
| `enqueue_command` | Sent again when a queue line is seen; `None` disables it. |
| `timeout` | Default seconds to wait for readiness. |

`LobbyResult` contains `joined`, `server`, `reason` (`"ready"`, `"timeout"`, `"disconnected"`) and the
observed `messages`.

**Gotchas**

- A network that uses a GUI compass or menu selector cannot be driven by chat commands; extend the
  helper or write a custom flow for it.
- Patterns are searched case-insensitively in `ChatMessage.content`, not in formatted server JSON.
- Success is text-based. Confirm the destination with a real game-state check if it matters.

## Composing helpers with commands

Because everything goes through the scheduler, helpers and commands can coexist:

```python
from pyflayer.ext import commands

app = commands.Bot("Steve", host="127.0.0.1", prefix="!")

@app.command()
async def stop(ctx: commands.Context) -> None:
    ctx.bot.actions.stop()
    await ctx.reply("stopped current action")

@app.command()
async def mine(ctx: commands.Context) -> None:
    from pyflayer.automation import Gatherer

    result = await Gatherer(ctx.bot, targets="iron_ore", max_blocks=8).run()
    await ctx.reply(f"mined {result.count}")
```

Multi-bot clusters can give each bot a different role:

```python
for bot in cluster.bots:
    AntiAFK(bot, interval=40.0).start()
    ChatAutomation(bot).start()
```

!!! note "Unverified live surface"
    Swarm-wide automation, anti-cheat evasion and server-network-specific login flows are not
    verified. The helpers documented here are the tested surface.

## Next steps

- Read the [Automation API reference](../reference/api/automation.md) for signatures and members.
- See [Actions and pathfinding](pathfinding-actions.md) for the scheduler these helpers use.
- See [Events](events.md) for chat, spawn and entity events.
- Check the [cookbook](../cookbook.md) for combined recipes.
