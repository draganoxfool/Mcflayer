---
description: Design records, session logs and acceptance gates for people working on mcflayer itself.
---

# Project internals

## What you'll learn

- What this section contains and who it is for.
- Why it is separate from the user documentation.
- Where to find the design record, session log, task board and handoffs.

## Who this is for

This section is for maintainers and contributors working on the library. It records design intent,
implementation history and milestone handoffs. It is **not** part of the user-facing contract: if a
statement here conflicts with the source or the [API Reference](../reference/api/index.md), the source
wins.

## Contents

| Page | Purpose |
|---|---|
| [Session log](sessions.md) | Chronological record of work sessions. |
| [Task board](tasks.md) | Current checklist and verification status. |
| [Prompts and workflow](prompts.md) | The prompts and process used to build the project. |
| [Handoff M1](handoff/M1.md) | Transport, framing, data loader, codec compiler. |
| [Handoff M2](handoff/M2.md) | Login/Play state machine, event bus, bot core. |
| [Handoff M3](handoff/M3.md) | World state. |
| [Handoff M4](handoff/M4.md) | Physics and movement. |
| [Handoff M5](handoff/M5.md) | Commands, cogs, extensions, tasks. |
| [Handoff M6](handoff/M6.md) | Pathfinding and actions. |
| [Handoff M7](handoff/M7.md) | Swarm and shared worlds. |
| [Missing features](missing.md) | Known gaps and unimplemented automation categories. |
| [Doc issues](../DOC_ISSUES.md) | Documentation/source inconsistencies. |

## How to use it

- Read the [Architecture](../architecture.md) page first for the shipped contracts.
- Use the handoff for the milestone you are touching to understand intent and open gates.
- Keep new design records here, not in the user guide.

## Next steps

- [Architecture](../architecture.md)
- [Contributing](../contributing.md)
- [Roadmap](../roadmap.md)
