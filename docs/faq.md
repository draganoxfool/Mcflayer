---
description: Symptom-to-fix answers for the most common mcflayer problems, from login failures to pathfinding and swarm throttling.
---

# FAQ and troubleshooting

## What you'll learn

- The fastest fix for the most common connection, world, movement and command problems.
- Which problems are environment issues versus library bugs.
- How to get useful diagnostics before filing an issue.

## General diagnosis checklist

Before changing code, collect this:

```python
import logging
from pyflayer._internal.log import configure

configure(logging.DEBUG)       # short capture only
```

- The exact Minecraft version and protocol (this repository's reference is 1.8.9 / 47).
- Whether the server is offline-mode or online-mode.
- The full exception, including `exc.fields`.
- Whether the bot reached `SpawnEvent` (join and spawn are different).

## Connection

### `ValueError: host is required`

You constructed `Bot("Name")` without `host=`. Pass `host=` to the constructor or `connect(host=...)`.

### `TimeoutError` from `connect()`

The server never sent Join Game within `join_timeout` (default 20 s). Causes: wrong port, a
proxy/VPN, a modded server with a different protocol, or online-mode without auth. Try the
`pyflayer-connect` CLI first; it prints the failure reason.

### `LoginRejected`

The server refused the login. Read `exc.fields["reason"]`. Usually a whitelist, a ban, a full server,
or an online-mode server rejecting an offline session.

### `KickedError` immediately after join

Read `exc.reason.plain_text()`. Common reasons: "You are not whitelisted", "Invalid session" (online
mode), or anti-bot plugins. A kick is **not** retried by `run()`; see
[Errors and reconnect](concepts/errors.md).

### `UnsupportedVersion`

The requested version has no vendored data. This repository's verified target is 1.8.9. Loading data
for another version does not imply the bot's handlers support it.

### Online mode fails but offline works

`Bot` defaults to `OfflineAuth`. Pass a `MicrosoftAuth` provider as `auth=` and complete the device
code flow. See [Protocol and auth](reference/api/protocol.md#authentication).

## Spawn and position

### `bot.position` is `None`

You are joined but not spawned. `connect()` returns after Join Game; the position arrives with the
first position packet, which fires `SpawnEvent`. Wait for it:

```python
from pyflayer.events import SpawnEvent

await bot.connect()
await bot.wait_for(SpawnEvent, timeout=30)
```

### `AttributeError: 'NoneType' object has no attribute 'floored'`

Same cause: `bot.position` is `None`. Guard it or wait for spawn.

### Spawn event never fires

The server may be holding the player in a lobby, or the version is wrong. Check the CLI output and
server logs.

## World queries

### `ChunkNotLoaded`

You queried a block in a chunk the client has not received. Use `block_state_id_or(pos, 0)` for a
safe read, or wait for `ChunkLoadEvent` / a short delay after spawn. View distance is server-side.

### `find_blocks` returns `[]`

Either nothing matches, or the relevant chunks are not loaded. Increase `within`, wait for chunks, or
scan around a target chunk. A miss is not an error.

### Block names do not match what is in game

The bot uses the vendored `minecraft-data` names (`diamond_ore`, `grass`, …), not your server's
language files or plugin names. Use `mc.blocks.by_name()` to check.

### `OutOfWorldBounds`

The Y coordinate is outside the dimension's vertical range. 1.8 is 0–255.

## Movement and physics

### The bot never moves

Check, in order: spawned, not `dead`, current chunk loaded, physics loop running. If you passed
`tick_driver=` to `Bot`, the bot does not start its own loop; you must run the driver.

### Rubber-banding or "moved too quickly"

You are fighting the server. Do not send movement packets yourself, do not exceed 20 TPS, and do not
write controls while an action holds the movement lease. Use `bot.actions.goto(...)`.

### The bot walks into walls

Movement is relative to yaw. Set the look direction first, or use `GoTo`, which handles look.

### No `PhysicsTickEvent`

The physics loop only ticks while spawned, alive and in a loaded chunk, and pauses during teleport
confirmation.

### Stuck after a teleport

Do not spoof movement around a server teleport. Let the confirmation tick complete.

## Actions and pathfinding

### `ActionBusy`

Another action holds the resources you need. Pass `queue=True` to wait, lower the priority, or
cancel the other work with `bot.actions.stop()`.

### `ActionPreempted`

Something more important (for example `SurvivalMonitor` eating) took over. Catch it and decide
whether to retry.

### `NoPath`

A* only sees loaded chunks and refuses hazards. Try a nearer goal, wait for chunks, raise
`max_nodes`, or allow a partial path. Check `path.complete` when you use `allow_partial=True`.

### A custom action's controls raise `LeaseRevoked`

Your action was preempted. Check `lease.revoked` in long loops, or wrap a multi-packet operation in
`async with lease.critical():`.

## Commands and cogs

### Commands never fire

There is no default prefix. A message must be a whisper, start with a configured `prefix=`, match
`trigger=`, or name the bot. Add `prefix="!"` or address the bot by name.

### `CommandPrefixError`

You used `command_prefix=`. Use `prefix=` (or `prefix=("!", ".")`).

### `CommandNotFound` from `dispatch_command`

The command is not registered under that name. Check `bot.walk_commands()` and aliases.

### A cog loop never runs

The loop must be started (`self.loop.start()` in `__init__` or `cog_load`). Tick loops also need
physics to be running.

### Extension changes are not picked up

Python caches modules. Use `bot.reload_extension(name)`; calling `load_extension` twice raises
`ExtensionAlreadyLoaded`.

## Tasks

### `TypeError` when declaring a loop

The body is not `async def`, or you gave more than one of `seconds=`/`minutes=`/`hours=`.

### A loop dies after one error

Add an `@loop.error` handler; without one, the exception is logged and the loop stops.

## Swarm

### Bots are kicked during login

The server throttles rapid joins. Use `LoginStaggerPolicy` (the default) and avoid reusing one
account for several bots.

### `wait_until_ready` times out

Not every bot spawned inside the timeout. Check `cluster.metrics()` and the `BotErrorEvent` stream;
one bad account or a full server blocks readiness.

### The cluster is `degraded`

Tick callbacks exceed `tick_budget_ms` and the cluster hit `max_tick_groups`. Reduce work per bot,
raise the budget, or lower the bot count per group.

## Tooling

### `mkdocs build --strict` fails

Usually a broken internal link or a nav entry pointing at a missing file. Read the reported file and
anchor.

### Examples fail to import

Run `python -m compileall examples`; examples must import only public modules and be runnable
against a server or `FakeServer`.

### `python -m pytest` says no module named pytest

Use the project virtual environment: `.venv/bin/python -m pytest -q`.

## When it is a bug

Open an issue with: version/protocol, offline/online mode, minimal reproduction, full traceback and
`exc.fields`, and whether `FakeServer` reproduces it. If `FakeServer` reproduces it, it is almost
certainly a library bug. Documentation inconsistencies belong in
[DOC_ISSUES](DOC_ISSUES.md).

## Next steps

- [Errors and reconnect](concepts/errors.md)
- [Event Reference](reference/events/index.md)
- [Glossary](glossary.md)
