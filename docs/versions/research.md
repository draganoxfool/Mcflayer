# Version research

Research date: **2026-12-01**. No library code was changed for this phase.

## Sources and method

| Source | What was read | Role |
|---|---|---|
| `PrismarineJS/minecraft-data` at commit `00cce56d0312a2d2d667a1a276e0a445fadc382c` (master, 2026-11-27, "Add 26.4-pre-2 to pc protocolVersions.json") | `data/dataPaths.json`, `data/pc/common/protocolVersions.json`, and `protocol.json` / `version.json` for every representative version below | Version inventory, packet ids/names, packet layouts |
| Vendored checkout `tools/mineflayer_oracle/node_modules/minecraft-data` (`minecraft-data` 3.75.0) | Same files, older snapshot (last version 1.20.6) | Cross-check / offline reference |
| `tools/mineflayer_oracle/node_modules/prismarine-physics/lib/features.json` | Feature → version list | Physics feature flags. This is the canonical feature table in the Prismarine ecosystem; **minecraft-data itself does not ship a `features.json`** |
| Minecraft Wiki, *Java Edition protocol version numbers* | Protocol numbers and release dates | Cross-check of `protocolVersions.json` |

Every version/protocol pair in this document was read from `protocolVersions.json`; packet facts
were read from the corresponding `protocol.json` (following the `protocol` entry in `dataPaths.json`,
which is shared between patch releases). Facts that come only from published documentation and were
not checked against a running server are marked **unverified**.

## 1. What versions exist

`dataPaths.json` currently has **72 PC data keys**. `protocolVersions.json` has **847 entries**:
24 entries explicitly marked `"releaseType": "release"`, 203 marked `snapshot`, and 620 historic
entries with no `releaseType` field at all. The metadata is therefore not uniform: old release
entries simply predate the field. A version parser must not rely on `releaseType` being present.

### Naming-scheme change (important)

Mojang has **left the `1.x.y` scheme**. The current list of releases ends with:

| Release | Protocol | Data version |
|---|---:|---:|
| 1.21.9 | 773 | 4554 |
| 1.21.10 | 773 | 4556 |
| 1.21.11 | 774 | 4671 |
| **26.1** | **775** | 4786 |
| 26.1.1 | 775 | 4788 |
| 26.1.2 | 775 | 4790 |
| **26.2** | **776** | 4903 |
| **26.3** | **777** | 5023 |

The newest snapshot at the research commit is `26.4-pre-2` (protocol `1073742174`). Snapshot
protocol numbers use the high-bit convention (`10737418xx`); they are **out of scope** here.

Consequences for the library:

- Version strings must be treated as opaque names, not parsed as `major.minor.patch`. `26.1` is a
  release, not a pre-release of `1.26.1`.
- Aliases such as `1.8.9 → data key 1.8` are still needed, but new aliases must be data-driven.
- A protocol number does **not** uniquely identify a release: 775 covers 26.1, 26.1.1 and 26.1.2;
  773 covers 1.21.9 and 1.21.10; 763 covers 1.20 and 1.20.1. Protocol → version lookup must be
  documented as "first/last release with this protocol", not "the version".

### Data availability is narrower than the version list

Only **72** of the 847 protocol versions have a `dataPaths.json` entry, and a data key is not always
a release name (`1.8` is the key for 1.8.x, `1.7` for the 1.7.x family, `0.30c` for classic).
Among current releases:

- `26.2` and `26.3` exist in `protocolVersions.json` but **have no data directory yet**.
- `1.21.2` and `1.21.7` are releases that share another version's data
  (`1.21.3` and `1.21.8` respectively) and have no data key of their own.
- `1.20.4` reuses the `1.20.3` protocol file; `1.20.6` reuses `1.20.5`; `1.16.5` reuses `1.16.2`.
  Any fetcher must follow the per-file `dataPaths.json` mapping, not assume
  `pc/<version>/<file>.json`.

This project currently vendors **three** data snapshots: `1.8`, `1.20.4`, `26.1`. They were fetched
from master before this research commit; the lockfile work in Phase 4 will pin the exact commit per
version.

## 2. Protocol families

Families are defined by unrelated, independently observable wire breaks. Each boundary below is
backed by a `protocol.json` comparison (packet name set, packet layout, or type layout), not by a
guess from the version number. Patch releases inside a family are protocol-compatible for our
purposes; packet ids still have to come from each version's data.

| Family | Releases covered | Protocols | Decisive change(s) observed |
|---|---|---:|---|
| `legacy` | 1.7 – 1.8.9 | 4 – 47 | 16-bit `(block_id << 4) \| metadata` chunk sections, legacy slot (`i16` id, damage, named NBT), legacy entity metadata, named-root NBT, `position` packed **x26,y12,z26** (verified from `1.8/protocol.json`) |
| `combat` | 1.9 – 1.12.2 | 107 – 340 | `unload_chunk` added and `map_chunk_bulk` removed; `set_compression` moves out of play; `update_attributes → entity_update_attributes`, `update_entity_nbt` removed; off-hand/dual wielding; 1.12 recipes/advancements. Chunk sections still legacy |
| `flattening` | 1.13 – 1.14.4 | 393 – 498 | Global block-state ids replace id+metadata; VarInt item ids replace `i16`; namespaced ids; `declare_commands`/`tags`/`declare_recipes`; 1.14 adds `update_light`, `update_view_*`, heightmaps in `map_chunk`, and changes `position` to **x26,z26,y12** (verified from `1.20.4` data, which still has this layout) |
| `light` | 1.15 – 1.16.5 | 573 – 754 | Chunk height/biome data move into `map_chunk` fields; biomes palette in the chunk payload; dimensions become namespaced ids in Join Game; 1.16 nether/height changes. No packet-name break at 1.15.2, which is why this boundary is defined by layout, not names |
| `caves` | 1.17 – 1.18.2 | 755 – 758 | `map_chunk` is rewritten (bit-set section mask, heightmaps, biome array, separate light); overworld min Y −64 / height 384; 1.17 splits `world_border`/`title`/`combat_event`; 1.18 adds `simulation_distance` |
| `wild` | 1.19 – 1.19.4 | 759 – 762 | Signed chat family: `player_chat`, `system_chat`, `profileless_chat`, `chat_session_update`, `message_acknowledgement`; `chat` packet removed; `chunk_biomes`; player removal packet |
| `trails` | 1.20 – 1.20.1 | 763 | 1.20/1.20.1 share protocol 763; no family-level break captured here (treated as a stepping stone into `configuration`) |
| `configuration` | 1.20.2 – 1.20.4 | 764 – 765 | **Configuration state** (`start_configuration`, `configuration_acknowledged`, `finish_configuration`), `registry_data`, `feature_flags`, resource packs, `chunk_batch_start/finished`, `login_start` carries a mandatory UUID, network NBT becomes nameless. Verified from the vendored `1.20.4/protocol.json` |
| `components` | 1.20.5 – 1.20.6 | 766 | Item stacks become `Slot` with data components; chat command signing restructures (`chat_command_signed`, 1.20.6 reduced plain `chat_command` to just the command); cookies/transfer/debug packets |
| `1.21` | 1.21 – 1.21.11 | 767 – 774 | Incremental profile/registry changes; 1.21.2 adds `tick_end`/`player_input`; 1.21.5 replaces `chunkData`'s VarInt length prefix with `ByteArray` and changes heightmaps; 1.21.9 adds dialogs/debug packets. Verified from the vendored `26.1` data and upstream diffs |
| `26` | 26.1 – 26.3 | 775 – 777 | New year-based naming; 26.1 adds `game_rule_values`/`low_disk_space_warning` and a fluid count in chunk sections; 26.2/26.3 have no `minecraft-data` files at this commit |

The family list above is deliberately finer than "major era": a family is the unit of hand-written
adapter code, and a new family is only justified by a break the protocol schema cannot express
(chunk payload, block-state mapping, slot components, chat signing, configuration/login).

### What is data and what needs an adapter

| Concern | Expressed by `protocol.json`? | Consequence |
|---|---|---|
| Packet ids, names, field order, switches, arrays, options, bitfields | Yes | Must be generated; never hand-copied |
| `slot`, `position`, `nbt`, `entityMetadataLoop` | Partly (`slot`/`position` are data; slot/item metadata semantics are not) | Shared native codecs + a per-family `ItemStack`/`BlockState` model |
| Chunk section bytes | **No** — the packet carries an opaque `buffer`/`ByteArray` | Per-family chunk decoder |
| Block state numbering | Data files, but the mapping model differs pre/post flattening | Per-family `BlockState` mapping |
| Chat signing, configuration exchange | Packet layouts yes; rules no | Per-family chat/login adapter |
| Physics constants and rules | No | Per-family physics profile |

## 3. Breaking changes that matter for a bot

These are the changes a bot actually notices, in the order the library must implement them:

1. **Chunk format** (`legacy` → `flattening` → `caves` → `1.21`):
   legacy 16³ sections of `uint16` id+meta + nibble light + optional sky light + 256 biome bytes;
   1.13 paletted `uint16`-length-prefixed sections with int biome array; 1.14 heightmaps + chunk
   light; 1.17 bit-set masks; 1.18 column with block entities inline; 1.21.5 removes the VarInt
   length prefix on `chunkData`; 26.1 adds a fluid count to each section.
2. **Block states**: pre-1.13 `(id << 4) | metadata`, 1.13+ global state ids, 1.16+ non-spanning
   palette packing, 1.18+ height-aware palettes. One internal `BlockState` (name + properties +
   ids per family) is required.
3. **NBT/text**: named root for 1.8–1.20.1, nameless network root from 1.20.2, JSON chat vs NBT
   text components from 1.20.3. NBT strings use Java modified UTF-8 (already implemented).
4. **Slots/items**: legacy `i16` id + damage + NBT, 1.13 VarInt id + NBT, 1.20.5 `Slot` with data
   components. One `ItemStack` model, with components surfaced as a mapping (not implemented yet).
5. **Entity metadata**: 1.8's `(type << 5) | key` header vs 1.9+ indexed `(index << 5) | type`
   headers; 1.19.3+ metadata value ids changed again; 1.20.5 component-bearing slots inside metadata.
6. **Chat**: 1.8 JSON `chat`; 1.19+ `player_chat`/`chat_message` with signatures and session
   updates; 1.20.5+ split signed/unsigned command packets; 1.21.6+ chat sessions are
   per-connection. Offline-mode bots can omit signatures only where the server accepts unsigned
   chat; this must be an explicit, documented capability.
7. **Login/configuration**: 1.7–1.20.1 login → play; 1.20.2+ login → configuration → play, with
   registry data (dimension/biome/damage/enchantment registries), known packs, feature flags,
   resource-pack negotiation, and a server-driven `finish_configuration`.
8. **Physics**: 1.8 vs 1.9+ liquid gravity, 1.14 ladder jump-climb, 1.15 velocity-on-top, 1.17+
   swimming/pose changes, 1.20+ sneaking height changes. These are the six flags in
   `prismarine-physics/lib/features.json`.

## 4. Proposed support tiers

Tiers are earned by evidence, not declared. The definitions used by the library are in
`docs/versions/support-matrix.md`; this is the starting point after research.

| Version | Protocol | Proposed tier | Evidence today | Gap to the next tier |
|---|---:|---|---|---|
| **1.8.9** (data key `1.8`) | 47 | **Tier 1** | Existing unit/golden/loopback suite, live vanilla 1.8.9 probes recorded in `bugs.md`, full Bot API | — (baseline) |
| 1.20.4 | 765 | **Tier 3** | Data loads; every packet in every state/direction compiles with the current compiler; configuration packets exist in data | Codecs not golden-tested; no configuration adapter; no live login/basic play → cannot claim Tier 2 yet |
| 26.1 | 775 | **Tier 3** | Data loads; every packet compiles; chunk/heightmap/fluid-count layout identified | Same as 1.20.4, plus the 26.x naming and fluid-count format |
| 26.2, 26.3 | 776, 777 | **Unsupported** | No `minecraft-data` files exist at the research commit | Wait for upstream data |
| 1.21.11 and older | 4 – 774 | **Unsupported** (until fetched) | Version metadata exists, data not vendored | Phase 4 data fetcher; then Tier 3 by construction |
| 1.7 and older, snapshots/pre-releases | < 4, `10737418xx` | **Out of scope** | — | Explicitly not supported |

Recommended target once Phases 4–6 land (subject to real-server evidence):

- **Tier 1:** 1.8.9 **and** 1.20.4 (closest configuration-era representative) **and** 26.1 or 26.3
  once upstream data is available. One representative per major era, no more.
- **Tier 2:** the patch releases that share a Tier 1 family's protocol file (1.20.3, 1.20.6, 26.1.1,
  26.1.2, …) after codec golden tests and a login/basic-play smoke test.
- **Tier 3:** every other version for which `minecraft-data` has files, generated automatically by
  the data fetcher and labelled experimental.

This is a proposal. The final Tier 1 list needs two decisions from the maintainer: whether 26.x
should be a committed target before upstream data exists for 26.2/26.3, and whether online-mode
signed chat is in scope (it changes Tier 1 evidence for 1.19+).

## 5. Out of scope

- **Pre-1.7** (the pre-Netty protocol, protocols 1–3) and `0.30c` classic.
- **Snapshots and pre-releases** (protocol numbers with the `10737418xx` high-bit form, names such
  as `26.4-pre-2`, `1.21.2-pre3`). They appear in minecraft-data and are useful for family
  research, but they are not supported client targets.
- **Bedrock**. Only `pc` (Java Edition) data is considered; `edition="pc"` is enforced by the
  loader.
- **ViaVersion/ViaBackwards/ViaProxy translation**. A proxy reports one protocol and may speak
  another. The stopgap is documented in `docs/versions/viaversion.md` (Phase 8): auto-detection uses
  the status ping's protocol number and the library does not attempt to infer the backend version.

## 6. Facts deliberately marked unverified

- Exact Mojang release dates are not recorded here; protocol numbers are from `protocolVersions.json`
  and the Minecraft Wiki table.
- 1.13 flattening's precise state-id assignment is data-driven, not hand-derived; only the format
  change is claimed.
- 1.20.5 data-component semantics (which components exist, their codecs) are **not** verified beyond
  the presence of the `Slot` packet type; the support matrix will say so until a component adapter
  and real-server fixtures exist.
- 1.21.2 `tick_end` and 1.21.5 "no length prefix" are taken from upstream data layout changes; they
  are recorded as layout facts, not as physically observed server traffic.
- No real server of any version was started for this phase. Docker is available on the development
  host, but vanilla server jars for the versions above were not downloaded and no anti-cheat soak
  was run.

## 7. Open decisions for the maintainer

1. Which versions become Tier 1 (proposal: 1.8.9 + 1.20.4 + one 26.x release).
2. Minimum coverage: one representative per family, or every release with data?
3. Bundle more data in the wheel, or keep only 1.8.9 and fetch the rest (proposal: hybrid).
4. Signed chat for online mode: full profile-key/session implementation, or document offline-only
   chat as a gated feature?
