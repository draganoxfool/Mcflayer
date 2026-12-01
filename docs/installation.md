---
description: Install mcflayer, create a virtual environment, and verify the import name.
---

# Installation

## What you'll learn

- How to install mcflayer into an isolated environment.
- Which Python version and hard dependencies you need.
- How to verify the install before writing a bot.
- How to install the optional documentation toolchain.

## Requirements

| Requirement | Value |
|---|---|
| Python | 3.11 or newer (the test suite is run on 3.14) |
| Operating system | Any platform supported by asyncio and `cryptography` |
| Minecraft target | Java Edition 1.8.9 (protocol 47) is bundled; other pinned versions can be fetched |
| Required runtime packages | `numpy`, `msgspec`, `cryptography`, `httpx`, `dnspython` |

mcflayer installs its hard dependencies automatically. There are no optional extras required for a
basic bot.

## Create a virtual environment

Always install into a virtual environment so the library's pinned dependencies cannot disturb a
system Python.

=== "Linux / macOS"

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    pip install mcflayer
    ```

=== "Windows (PowerShell)"

    ```powershell
    py -3.11 -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install mcflayer
    ```

## Install from source

Use this when you are developing against the repository or want the examples and tests.

```bash
git clone https://github.com/draganoxfool/Mcflayer.git
cd Mcflayer
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

The editable install makes `import pyflayer` resolve to `src/pyflayer`, so docstring and code
changes take effect immediately.

## Verify the install

```python
import pyflayer

print(pyflayer.__version__)
print(pyflayer.PROTOCOL_VERSION)      # 47
print(pyflayer.REFERENCE_VERSION)     # 1.8.9
```

Run it:

```bash
python -c "import pyflayer; print(pyflayer.__version__, pyflayer.PROTOCOL_VERSION)"
```

Expected output resembles:

```text
2.0.0 47
```

You can also inspect the bundled data without a network connection:

```python
from pyflayer import McData

mc = McData.load("1.8.9")
print(mc.version.protocol)            # 47
print(mc.blocks.get("stone").id)      # 1
```

## Fetch another Minecraft version

The wheel bundles the 1.8.9 dataset. Other versions are downloaded from the
`minecraft-data` commit pinned in `data/versions.lock`, with SHA-256 and size checks:

```bash
python -m pyflayer data list
python -m pyflayer data fetch 1.20.4
```

Copy the printed path into `PYFLAYER_DATA_DIR` before loading that version:

```bash
export PYFLAYER_DATA_DIR="$HOME/.cache/pyflayer/minecraft-data/00cce56d0312"
```

Use `PYFLAYER_CACHE_DIR` to put the cache somewhere else. 1.8.9 is the Tier 1 reference;
1.12.2, 1.20.4 and 26.1 are wired Tier 2 families with in-process tests but no live-server
guarantee. See the [support matrix](versions/support-matrix.md).

## Install the documentation toolchain

The docs are built with MkDocs Material and mkdocstrings. These are not runtime dependencies.

```bash
python3 -m venv .venv-docs
source .venv-docs/bin/activate
pip install -r requirements-docs.txt
mkdocs serve          # live preview at http://127.0.0.1:8000
mkdocs build --strict # fail on broken links or missing pages
```

## Troubleshooting the install

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError: No module named 'pyflayer'` | Installed the distribution under the wrong interpreter, or forgot to activate the venv. | Activate the venv, then `pip install mcflayer`. |
| `ModuleNotFoundError: No module named 'mcflayer'` | You imported the distribution name. | Import `pyflayer`, not `mcflayer`. |
| `UnsupportedVersion` at runtime | You requested a version with no bundled data. | Use `version="1.8.9"`, or run `python -m pyflayer data list` and `data fetch <version>`; see [Packaging and version data](versions/packaging.md). |
| `cryptography` fails to build | No wheel for your platform/Python. | Upgrade pip, or use a supported Python version. |
| Docs build warns about a missing page | A nav entry or link points at a file that does not exist. | Fix the path; `mkdocs build --strict` reports the exact file. |

## Next steps

- [Quickstart](quickstart.md) — connect your first bot.
- [asyncio and the event loop](concepts/asyncio.md) — the concurrency model the library assumes.
- [FAQ / Troubleshooting](faq.md) — runtime problems after the install.
