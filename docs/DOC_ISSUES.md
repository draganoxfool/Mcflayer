---
description: Documentation and source inconsistencies found while rewriting the docs, with severity and location.
---

# DOC_ISSUES

## What you'll learn

- Which places where the source and the documentation disagree.
- Whether each item is a docs fix, a behaviour bug, or intentional.
- Where to look in the source.

This report records inconsistencies found during the documentation rewrite. Documentation was changed
to match the source; behaviour was **not** changed. Items marked **source** are real behaviour that
the docs now describe honestly but that maintainers may want to fix.

## Summary

| # | Item | Type | Severity |
|---|---|---|---|
| 1 | `ChunkUnloadEvent` is never dispatched | source | medium |
| 2 | `GoalReachedEvent.goal` is a waypoint, not a goal | source | low |
| 3 | `EntityMoveEvent.old_position` is always `None` | source | low |
| 4 | `tasks.loop(time=...)` is accepted and silently ignored | source | low |
| 5 | `Bot.find_blocks` has no `around` argument | API asymmetry | low |
| 6 | Legacy architecture doc claimed `command_prefix=` raises `TypeError` | docs | fixed |
| 7 | `ChunkUnloadEvent` docs implied it fired | docs | fixed |
| 8 | Event reference implied `GoTo` is the only `GoalReachedEvent` source | docs | fixed |

## Details

### 1. `ChunkUnloadEvent` is never dispatched

- **Docs said:** a chunk column was removed, with a `pos` payload.
- **Source does:** `ChunkUnloadEvent` exists in `src/pyflayer/events/catalog.py` but nothing
  constructs or dispatches it. Respawn and disconnect clear the world without emitting it.
- **Location:** `src/pyflayer/events/catalog.py`, `src/pyflayer/bot/bot.py`.
- **Action:** event reference now marks it as reserved and warns that `wait_for` will time out.
- **Recommendation:** either dispatch it from `World.unload_chunk`/`clear` call sites or remove it
  from the catalog.

### 2. `GoalReachedEvent.goal` is a waypoint, not a goal

- **Docs said:** the goal that was reached.
- **Source does:** `PathExecutor` dispatches `GoalReachedEvent(goal=path.end)`, where `path.end` is a
  `BlockPos` (or `None`). It is not the `Goal` object used for planning.
- **Location:** `src/pyflayer/pathfinder/executor.py`.
- **Action:** event reference documents `goal` as the final waypoint.
- **Recommendation:** rename the field or pass the actual goal.

### 3. `EntityMoveEvent.old_position` is always `None`

- **Docs said:** the previous position.
- **Source does:** the field exists with default `None` but no dispatch site sets it.
- **Location:** `src/pyflayer/events/catalog.py`, entity handlers in `src/pyflayer/bot/bot.py`.
- **Action:** event reference marks it reserved.
- **Recommendation:** populate it from the tracker before applying the move, or remove it.

### 4. `tasks.loop(time=...)` is accepted and ignored

- **Docs said:** (discord.py familiarity) `time=` is an alias.
- **Source does:** `loop(..., time=...)` deletes the value and schedules nothing; only `seconds`,
  `minutes`, `hours` or `ticks` schedule work.
- **Location:** `src/pyflayer/ext/tasks/loop.py`.
- **Action:** Tasks API notes that `time=` is accepted but not scheduled.
- **Recommendation:** raise `TypeError` for `time=` or implement it.

### 5. `Bot.find_blocks` has no `around`

- **Docs said:** some examples showed `World.find_blocks(..., around=...)`.
- **Source does:** `World.find_blocks` accepts `around`; `Bot.find_blocks` always uses the bot's
  position and exposes only `within` and `count`.
- **Location:** `src/pyflayer/bot/bot.py`, `src/pyflayer/world/world.py`.
- **Action:** docs distinguish the two signatures.
- **Recommendation:** add `around=` to `Bot.find_blocks` for parity.

### 6. Legacy architecture doc used the wrong exception

- **Docs said:** passing `command_prefix=` raises `TypeError`.
- **Source does:** it raises `CommandPrefixError` (a command-layer error).
- **Location:** historical `docs/ARCHITECTURE.md` (now under `legacy-docs/`).
- **Action:** new docs use `CommandPrefixError`.

### 7. `ChunkUnloadEvent` docs implied dispatch

- **Docs said:** a normal lifecycle event.
- **Action:** corrected; see item 1.

### 8. `GoalReachedEvent` source attribution

- **Docs said:** `GoTo` emits path events.
- **Source does:** `PathStartedEvent` comes from `GoTo`; `PathUpdatedEvent`, `PathResetEvent` and
  `GoalReachedEvent` come from `PathExecutor`, including when used directly. For a partial path,
  `GoalReachedEvent` still fires at the partial end.
- **Location:** `src/pyflayer/actions/basic.py`, `src/pyflayer/pathfinder/executor.py`.
- **Action:** event reference attributes each event to its real emitter.

## Verification snapshot

- `python -m compileall examples`: checked.
- `mkdocs build --strict`: clean after these fixes.
- `pytest -q`: existing suite passes.
- Only Minecraft 1.8.9 / protocol 47 is a verified target; live anti-cheat and multi-bot soak gates
  remain open (see [Roadmap](roadmap.md)).

## Next steps

- [Internals: missing features](internals/missing.md)
- [Roadmap](roadmap.md)
- [Contributing](contributing.md)
