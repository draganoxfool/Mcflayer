"""Data directory resolution shared by the loader and the version registry."""

from __future__ import annotations

import os
from pathlib import Path

from pyflayer.errors import DataError

__all__ = ["bundled_data_dir", "default_cache_dir", "default_data_dir"]


def bundled_data_dir() -> Path:
    """Return the read-only data directory shipped with the package or checkout.

    Unlike :func:`default_data_dir`, this ignores ``PYFLAYER_DATA_DIR``. Resolution order:

    1. the ``pyflayer/_data`` directory inside an installed wheel;
    2. ``<repo>/data`` next to ``src/``;
    3. ``./data``.
    """
    packaged = Path(__file__).resolve().parents[1] / "_data"
    if packaged.exists():
        return packaged
    repo = Path(__file__).resolve().parents[3] / "data"
    if repo.exists():
        return repo
    cwd = Path.cwd() / "data"
    if cwd.exists():
        return cwd
    raise DataError(
        "cannot find bundled minecraft-data; reinstall mcflayer or set PYFLAYER_DATA_DIR"
    )


def default_data_dir() -> Path:
    """Return the first existing data directory, preferring ``PYFLAYER_DATA_DIR``.

    Resolution order:

    1. ``PYFLAYER_DATA_DIR`` (a full ``minecraft-data/data`` checkout or fetched cache);
    2. the ``pyflayer/_data`` directory inside an installed wheel;
    3. ``<repo>/data`` next to ``src/``;
    4. ``./data``.
    """
    env = os.environ.get("PYFLAYER_DATA_DIR")
    if env:
        path = Path(env).expanduser()
        if not path.exists():
            raise DataError("PYFLAYER_DATA_DIR does not exist", path=str(path))
        return path
    return bundled_data_dir()


def default_cache_dir() -> Path:
    """Return the base directory for fetched minecraft-data.

    ``PYFLAYER_CACHE_DIR`` wins; otherwise use the platform cache convention. The fetcher adds a
    commit-specific subdirectory, so changing the pinned commit never mixes snapshots.
    """
    env = os.environ.get("PYFLAYER_CACHE_DIR")
    if env:
        return Path(env).expanduser()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            return Path(base) / "pyflayer" / "Cache"
        return Path.home() / "AppData" / "Local" / "pyflayer" / "Cache"
    xdg = os.environ.get("XDG_CACHE_HOME")
    root = Path(xdg).expanduser() if xdg else Path.home() / ".cache"
    return root / "pyflayer"
