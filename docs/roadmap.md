---
description: What is implemented, what is verified, and which live gates remain open.
---

# Roadmap

## What you'll learn

- Which milestones are implemented and which are verified.
- The difference between "implemented" and "accepted".
- Which gates are environment-dependent and cannot be claimed by unit tests alone.

## Reference target

**Minecraft 1.8.9 / protocol 47** is the Tier 1 reference. 1.12.2, 1.20.4 and 26.1 are wired
Tier 2 families with in-process coverage. Live-server, anti-cheat and long-running soak gates are
still environment-dependent; see the [support matrix](versions/support-matrix.md).

## Status

| Milestone | Scope | Implementation | Verification |
|---|---|---|---|
| M1 | Transport, framing, data loader, codec compiler | Done | Unit + golden tests |
| M2 | Login/Play state machine, event bus, bot core, auth | Done | Unit + loopback (`FakeServer`) |
| M3 | World: chunks, blocks, entities, inventory | Done | Fixtures + invariant tests |
| M4 | 20 TPS physics, tick driver, movement | Done | Deterministic engine tests |
| M5 | Commands, cogs, extensions, tasks | Done | Unit tests under `FakeClock` |
| M6 | Pathfinding and action scheduler | Done | Unit tests; **live scenarios and 50k-node performance gate open** |
| M7 | Swarm and shared worlds | Done | Unit tests; **live multi-bot soak open** |

## Open gates

These are explicitly **not** verified by this repository's automated tests:

1. **Live vanilla/Paper anti-cheat soak.** A scripted walk course on a real server with no "moved too
   quickly" warnings and no setbacks.
2. **50-bot Paper soak.** Sustained multi-bot load, resource benchmarks and tick-budget behaviour.
3. **50k-node pathfinding performance.** Search time and memory at the upper node budget.
4. **Additional protocol versions.** 1.12.2, 1.20.4 and 26.1 are wired and covered by the
   in-process harness, but not yet live-verified on real servers or anti-cheat.

If your deployment depends on one of these, measure it in your environment before relying on it.

## Planned direction

- Broaden verified protocol coverage only with matching tests.
- Tighten physics parity against reference traces.
- Expand swarm coordination primitives and metrics.
- Keep the public API stable; documentation changes must not change behaviour.

## How to read "done"

"Done" means the code exists and is covered by the test suite described in
[Architecture](architecture.md). It does not mean every live environment behaves identically. Treat
the open gates above as the boundary of the guarantee.

## Next steps

- [Changelog](changelog.md)
- [Architecture](architecture.md)
- [Concepts: multi-bot swarms](concepts/swarm.md) — what is and is not verified.
