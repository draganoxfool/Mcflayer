"""Data directory resolution shared by the loader and the version registry."""

from __future__ import annotations

import os
from pathlib import Path

from pyflayer.errors import DataError

__all__ = ["default_data_dir"]


def default_data_dir() -> Path:
    """Return the first existing data directory, preferring ``PYFLAYER_DATA_DIR``.

    Resolution order:

    1. ``PYFLAYER_DATA_DIR`` (a full ``minecraft-data/data`` checkout);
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
        "cannot find minecraft-data; set PYFLAYER_DATA_DIR to a minecraft-data/data checkout"
    )
