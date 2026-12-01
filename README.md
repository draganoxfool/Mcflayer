<div align="center">

# ⛏️ mcflayer

### Asyncio library for Minecraft Java Edition bots

mcflayer provides protocol, world, physics, action, command, and multi-bot APIs. 1.8.9 is the
Tier 1 reference target; 1.12.2, 1.20.4 and 26.1 are wired Tier 2 families covered by the
in-process harness. Live-server and anti-cheat guarantees remain deployment-specific.

[![PyPI](https://img.shields.io/badge/pypi-mcflayer-blue?style=for-the-badge&logo=pypi&logoColor=white)](https://pypi.org/project/mcflayer/)
[![Python](https://img.shields.io/badge/python-3.11+-yellow?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Minecraft](https://img.shields.io/badge/minecraft-1.8.9_|_1.12.2_|_1.20.4_|_26.1-green?style=for-the-badge)](#)
[![Protocol](https://img.shields.io/badge/protocol-47_|_340_|_765_|_775-orange?style=for-the-badge)](#)
[![Docs](https://img.shields.io/badge/docs-MkDocs_Material-purple?style=for-the-badge)](#documentation)

Install the `mcflayer` distribution and import `pyflayer`.

</div>

---

## Features

| | |
|---|---|
| **Transport and authentication** | Connection, framing, encryption, status, and authentication components |
| **World state** | Chunk, block, entity, and inventory models for the implemented reference target |
| **Physics and actions** | Physics tick driver, collision, pathfinding, and scheduled bot actions |
| **Commands and tasks** | discord.py-inspired commands, cogs, extensions, and scheduled tasks |
| **Swarm** | Multi-bot clusters, shared chunk storage, login staggering, coordination, and metrics |
| **Verification** | Unit, golden, and loopback tests; live validation remains subject to roadmap gates |

---

## 🗺️ Roadmap

Reference target: **Minecraft 1.8.9 / protocol 47**. The vendored `minecraft-data` files are a
subset and do not, by themselves, indicate protocol or feature support. The current matrix is:

| Version | Tier | Status |
|---|---:|---|
| 1.8.9 | 1 | Full Bot API, live-verified reference |
| 1.12.2 | 2 | Combat adapter, in-process login/configuration tests |
| 1.20.4 | 2 | Configuration adapter, in-process login/configuration tests |
| 26.1 | 2 | 26.x adapter, fluid-count chunks, in-process tests |

See [the support matrix](docs/versions/support-matrix.md) for the exact evidence and open gates.

| Milestone | Scope | Status |
|:---:|---|:---:|
| **M1–M3** | Transport, bot core, and world state | Implemented; see roadmap for verification status |
| **M4–M5** | Physics, movement, commands, and tasks | Implemented |
| **M6** | Pathfinding and actions | Implemented; roadmap validation gates remain outstanding |
| **M7** | Swarm and shared worlds | Implemented; live soak deferred |
| **Gate** | Live vanilla/Paper anti-cheat soak | Environment-dependent |

📓 Dig deeper: [Session log](docs/sessions.md) · [Task board](docs/tasks.md)

---

## 📦 Install

```bash
pip install mcflayer
```

The PyPI distribution is **`mcflayer`**; the import package is **`pyflayer`**:
> ```python
> import pyflayer
> ```

The wheel bundles the 1.8.9 dataset, so the Quick Start is offline. Other pinned versions are
fetched with integrity checks:

```bash
python -m pyflayer data list
python -m pyflayer data fetch 1.20.4
# then set PYFLAYER_DATA_DIR to the path printed by the command
```

See [Packaging and version data](docs/versions/packaging.md) for the cache and lockfile rules.

---

## ⚡ Quick Start

```bash
# 1. Set up your environment
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]

# 2. Ping a server
python -m pyflayer.protocol.status play.example.org

# 3. Join, read chat, say hi
python -m pyflayer.cli play.pika-network.net --username Steve --timeout 15 --chat hello

# 4. Run the tests
pytest
```

---

## 🗂️ Project Layout

```
src/pyflayer/   🧠 library code (src layout, fully typed)
data/pc/         📚 versioned subsets of PrismarineJS/minecraft-data (MIT; see dataPaths.json)
tests/          🧪 unit, golden and loopback tests
docs/           📖 MkDocs site: architecture, roadmap, prompts, modules, sessions, tasks
examples/       🎯 runnable demos, including M4 physics, M5 commands and M7 swarm
```

---

## 📖 Documentation

Built with **MkDocs (Material theme)**.

```bash
pip install -r requirements-docs.txt
mkdocs serve
```

Read the Docs builds the same site from `.readthedocs.yaml`.

---

<div align="center">

**Built with ⛏️ and ☕ · Licensed data courtesy of [PrismarineJS/minecraft-data](https://github.com/PrismarineJS/minecraft-data) (MIT)**

</div>
