---
description: Release history for mcflayer, newest first, with the verified reference target.
---

# Changelog

## What you'll learn

- What changed in each release.
- Which releases are covered by the 1.8.9 reference target.

This changelog is summarized from the repository history. The verified reference target throughout is
**Minecraft 1.8.9 / protocol 47**; newer vendored data does not imply verified support.

## 2.0.1

- Fixed 1.12.2 chunk decoding to read the bits-per-block palette and packed-long section layout
  instead of the 1.8 flat array.
- Fixed 26.1 Join Game to read `worldState` and its game mode, and send `MovementFlags` on
  movement packets.
- Added the `pyflayer.automation` helpers for anti-AFK, chat triggers, gathering, mob farming and
  lobby navigation.

## 2.0.0

- Added the version registry, data-driven feature flags and family adapters. `Bot` accepts
  `version="auto"`, release names and protocol numbers; unsupported families fail with
  `UnsupportedVersion`/`UnsupportedFeatureError` instead of silently using 1.8.9 behaviour.
- Added the schema compiler (interpreted, generated and compile-on-first-use backends) and the
  verified data fetcher/lockfile CLI. The wheel bundles 1.8.9; 1.12.2, 1.20.4 and 26.1 are
  pinned for fetch.
- Added the combat adapter for 1.12.2 and modern adapters for 1.20.4 and 26.1, including
  configuration-state login, paletted chunk decoding, global block states, modern settings/chat
  packets and per-family physics profiles.
- Added the 26.1 chunk-section fluid count and the 1.21.5+ no-length-prefix paletted container
  path.
- **Support status:** 1.8.9 is Tier 1. 1.12.2, 1.20.4 and 26.1 are Tier 2: wired, with
  login/configuration, chunk and packet round trips covered in-process, but not yet validated
  against live servers or anti-cheat. See the [support matrix](versions/support-matrix.md).

## 1.1.1

- Documentation rewritten around Quickstart, Guide, Cookbook, Event Reference and API Reference.
- Added runnable examples and offline `FakeServer` workflows.
- Clarified swarm verification status and roadmap gates.

## 1.0.0

- First stable release of the transport, bot, world, physics, commands and swarm layers.
- M7 swarm: `BotCluster`, shared chunk stores, login staggering, claims, blackboard, path cache and
  metrics.

## 0.9.0

- Release preparation and packaging fixes.
- Swarm release example added.

## 0.8.0

- Inventory slot management, window clicking, item use, block placing and block breaking.
- Bot actions split into focused modules (`windows.py`, `interactions.py`).
- Slash-command handling and optional command prefixes.

## Pre-0.8.0 milestones

| Milestone | Scope |
|---|---|
| M1 | Transport, VarInt framing, data loader, codec compiler. |
| M2 | Login/Play state machine, event bus, minimal bot, auth. |
| M3 | World state: chunks, blocks, entities, inventory. |
| M4 | 20 TPS physics, drift-compensated tick driver, movement. |
| M5 | Commands, cogs, extensions, tasks. |
| M6 | Pathfinding and the action scheduler. |
| M7 | Swarm and shared worlds. |

## Unreleased / open gates

- Live multi-bot soak against a production server.
- Anti-cheat compliance gate on vanilla/Paper.
- 50k-node pathfinding performance gate.
- Additional protocol versions beyond 1.8.9.

See [Roadmap](roadmap.md) for the current status of these items.

## Next steps

- [Roadmap](roadmap.md)
- [Installation](installation.md)
- [Architecture](architecture.md)
