# Packaging and version data

The wheel ships enough data to connect to **1.8.9 without a network**, and fetches other
versions on demand from a pinned `minecraft-data` commit. This is the hybrid option from the
version-support plan.

## Options considered

| Option | Pros | Cons |
|---|---|---|
| **A. Bundle everything** | One artifact; no fetch step; works offline. | Every release grows with all protocol, block and item files; users pay for versions they never use. |
| **B. Per-version packages** | Small core; users install only what they need; normal dependency resolution. | Many PyPI packages and releases to maintain; extras and version skew are easy to get wrong. |
| **C. Fetch on demand** | Tiny install; new data does not require a new wheel. | Needs network once; must handle offline, pins, integrity and cache safety. |
| **Hybrid (chosen)** | Offline Quick Start, small wheel, and a verified path for every other version. | Two data locations to explain and test. |

The source checkout still contains 1.8, 1.20.4 and 26.1: the generated-codec and registry
tests need all three. The **published wheel stages only the 1.8.9 dataset** through
`tools/hatch_build.py`; the resulting wheel is about 350 KB. The 1.20.4 and 26.1 snapshots are
available through the fetcher.

## Install and use another version

The bundled data is used automatically:

```bash
pip install mcflayer
python -m pyflayer data list
```

```text
VERSION  PROTOCOL TIER STATUS   LOCATION
1.12.2        340    - missing
1.20.4        765   T3 missing
1.8.9          47   T1 bundled  /.../pyflayer/_data
26.1          775   T3 missing
```

Fetch a pinned version:

```bash
python -m pyflayer data fetch 1.20.4
# 1.20.4: 9 downloaded, 0 reused -> ~/.cache/pyflayer/minecraft-data/00cce56d0312
# use it with PYFLAYER_DATA_DIR=~/.cache/pyflayer/minecraft-data/00cce56d0312
export PYFLAYER_DATA_DIR="$HOME/.cache/pyflayer/minecraft-data/00cce56d0312"
```

Fetch every version in the lockfile:

```bash
python -m pyflayer data fetch --all
```

`fetch` is idempotent: existing files whose size and SHA-256 match are reused, so a second
run works offline. The fetcher never downloads a version that is not in `versions.lock`;
unknown versions produce an error listing the pinned versions.

The equivalent script entry point is `pyflayer-data`:

```bash
pyflayer-data list
pyflayer-data fetch 1.21.11  # error: not pinned
```

> `data fetch all` means **all locked versions**, not every version in minecraft-data. This is
> deliberate: every fetch must have a known checksum.

## Cache and environment

| Variable | Meaning |
|---|---|
| `PYFLAYER_DATA_DIR` | Data directory used by `McData.load` and the version registry. Point it at a fetched cache to use fetched versions. |
| `PYFLAYER_CACHE_DIR` | Base directory for fetched data. Defaults to the platform user cache (`~/.cache/pyflayer` on Linux). |

The fetcher stores a complete data root under `<cache>/minecraft-data/<commit[:12]>`: the
bundled common metadata and 1.8.9 data are copied in, then locked files are added. A different
pinned commit therefore gets a separate directory and never mixes snapshots.

## Integrity and safety

- The source URL and commit come from `data/versions.lock`; the source must be HTTPS.
- Every file records its source path, byte size and SHA-256. **Size and digest are checked
  before the file is written**, and writes are atomic (`os.replace`).
- Downloads are JSON data only. Nothing from the cache is imported or executed.
- A corrupt or tampered payload raises `DataError` and leaves the previous file in place.
- Redirects that leave HTTPS are rejected.
- A missing cache plus no network produces an actionable `DataError`; it never falls back to
  unverified data.

## The lockfile

`data/versions.lock` is shipped in the wheel. Each entry records the user-facing name,
protocol, and the nine files the loader reads. The current lock contains:

| Key | Name | Protocol |
|---|---|---:|
| `1.8` | 1.8.9 | 47 |
| `1.12.2` | 1.12.2 | 340 |
| `1.20.4` | 1.20.4 | 765 |
| `26.1` | 26.1 | 775 |

Only the first and the two modern entries are vendored in the source tree; `1.12.2` exercises
the fetch path.

Regenerate or add an entry after refreshing vendored data:

```bash
python tools/lock_minecraft_data.py 1.8 1.20.4 26.1 1.12.2
```

The tool downloads each file from the pinned commit, verifies that any vendored copy is
byte-identical, and rewrites the lock. Changing the commit is a code change: update
`tools/lock_minecraft_data.py`, rerun it, refresh the vendored snapshots, and rerun the full
suite. The [research notes](research.md) describe protocol families and the evidence behind
current tier assignments.

## What this does not claim

Bundling or fetching a version's data does **not** make the Bot API work for it. A fetched
version still needs a family adapter, generated codecs, integration fixtures and a tier
assignment. Today only 1.8.9 is Tier 1; 1.20.4 and 26.1 are Tier 3 (data and codecs, not
verified live). See the research notes for the current matrix and gaps.
