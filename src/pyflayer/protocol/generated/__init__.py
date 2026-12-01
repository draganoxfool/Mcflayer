"""Checked-in generated protocol codecs.

Each version lives in ``v<data-key>``; run ``python tools/generate_codecs.py --version X`` to
regenerate it. The generated modules are verified against the interpreted fallback and the
compile-on-first-use codecs by ``tests/test_schema_parity.py``.
"""

from __future__ import annotations

from importlib import import_module
from types import ModuleType

__all__ = ["for_version"]


def for_version(version_key: str) -> ModuleType:
    """Import the generated package for a ``minecraft-data`` key (``1.8``, ``26.1``)."""
    cleaned = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in version_key).lstrip("_")
    return import_module(f".v{cleaned}", __package__)
