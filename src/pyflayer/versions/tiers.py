"""Support tiers, loaded from ``data/pc/common/tiers.json``.

Tiers are claims backed by evidence, not marketing labels:

* **Tier 1** — full Bot API, tested against a real server in CI.
* **Tier 2** — protocol-compatible: codecs golden-tested, login and basic play verified; missing
  higher-level features raise :class:`~pyflayer.errors.UnsupportedFeatureError`.
* **Tier 3** — data only: data loads and codecs generate, not verified live. Experimental.

A version absent from the table is unsupported. The table is deliberately data so the Phase 8
matrix generator can rewrite it from test results without touching code.
"""

from __future__ import annotations

import json
from enum import IntEnum
from functools import lru_cache
from pathlib import Path
from typing import Any

from pyflayer.data.paths import default_data_dir
from pyflayer.data.versions import Version
from pyflayer.errors import DataError, UnsupportedVersion

__all__ = [
    "Tier",
    "require_tier",
    "supported_versions",
    "tier_for",
]


class Tier(IntEnum):
    """Support tier values; lower is stronger."""

    SUPPORTED = 1
    PROTOCOL_COMPATIBLE = 2
    DATA_ONLY = 3


@lru_cache(maxsize=4)
def _table_at(data_dir: str) -> dict[str, dict[str, Any]]:
    path = Path(data_dir) / "pc" / "common" / "tiers.json"
    try:
        raw = json.loads(path.read_bytes())
    except (OSError, json.JSONDecodeError) as exc:
        raise DataError("cannot read tiers.json", path=str(path)) from exc
    versions = raw.get("versions") if isinstance(raw, dict) else None
    if not isinstance(versions, dict):
        raise DataError("tiers.json must contain a 'versions' object", path=str(path))
    return {str(name): dict(entry) for name, entry in versions.items() if isinstance(entry, dict)}


def _table() -> dict[str, dict[str, Any]]:
    return _table_at(str(default_data_dir()))


def tier_for(version: str | int | Version) -> Tier | None:
    """Tier for a version, or ``None`` when it is unsupported."""
    table = _table()
    candidates: tuple[str, ...]
    if isinstance(version, Version):
        candidates = (version.display_name, version.key)
    elif isinstance(version, int):
        try:
            resolved = Version.from_protocol(version)
        except UnsupportedVersion:
            return None
        candidates = (resolved.display_name, resolved.key)
    else:
        candidates = (version,)
        try:
            resolved = Version.resolve(version)
        except UnsupportedVersion:
            resolved = None
        if resolved is not None:
            candidates = (version, resolved.display_name, resolved.key)
    for name in candidates:
        entry = table.get(name)
        if entry is not None:
            try:
                return Tier(int(entry.get("tier", 0)))
            except (TypeError, ValueError):
                return None
    return None


def supported_versions(max_tier: int = 2) -> tuple[str, ...]:
    """Version names at or above a tier threshold (Tier 1 then 2)."""
    table = _table()
    entries: list[tuple[int, str]] = []
    for name, entry in table.items():
        try:
            tier = int(entry.get("tier", 0))
        except (TypeError, ValueError):
            continue
        if 0 < tier <= max_tier:
            entries.append((tier, name))
    return tuple(name for _, name in sorted(entries))


def require_tier(version: str | int | Version, maximum: int = 2) -> Tier:
    """Return the tier, raising when the version is above ``maximum`` or unknown."""
    tier = tier_for(version)
    if tier is None or tier > maximum:
        name = version.display_name if isinstance(version, Version) else str(version)
        raise UnsupportedVersion(
            "version is not supported at the requested tier",
            version=name,
            tier=None if tier is None else int(tier),
            supported=supported_versions(maximum),
        )
    return tier
