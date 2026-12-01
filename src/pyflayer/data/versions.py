"""Version registry backed by ``minecraft-data``.

The registry is built from the vendored ``data/pc/common/protocolVersions.json``. A
:class:`Version` carries everything the rest of the library needs to make version decisions:

* ``name`` — the user-facing release name (``"1.8.9"``, ``"1.20.4"``, ``"26.1"``);
* ``key`` — the ``minecraft-data`` data key (``"1.8"`` is shared by all 1.8.x releases);
* ``protocol`` and ``data_version``;
* ``release_type`` (``release`` / ``snapshot`` / ``unknown``);
* ``family`` — the protocol family used to pick a hand-written adapter.

Protocol → version is inherently one-to-many (1.21.9 and 1.21.10 share 773; 26.1, 26.1.1 and 26.1.2
share 775). :meth:`Version.from_protocol` returns the newest release with that protocol, while
:func:`version_for_protocol` keeps its historical meaning: the data key used to load files.

Examples:
    >>> Version.from_name("1.8.9").protocol
    47
    >>> Version.from_name("26.1").family
    '26'
    >>> version_key("1.20.4")
    '1.20.4'
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from pyflayer.data.paths import default_data_dir
from pyflayer.errors import DataError, UnsupportedVersion

__all__ = [
    "FAMILY_BOUNDARIES",
    "Version",
    "VersionInfo",
    "available_versions",
    "family_for_protocol",
    "normalize",
    "parse_version",
    "protocol_for",
    "version_for_protocol",
    "version_key",
]

#: Patch releases alias to the shared data key. ``1.8.9`` is the documented reference target even
#: though ``minecraft-data``'s ``version.json`` reports ``1.8.8``; both use protocol 47 and the same
#: files.
_ALIASES = {
    "1.8.9": "1.8",
    "1.8.8": "1.8",
    "1.8.7": "1.8",
    "1.8": "1.8",
    # Kept for compatibility with the previous hardcoded table; the vendored data has no 1.21.10
    # files even though upstream now does.
    "1.21.10": "1.21.9",
}

#: ``(minimum protocol, family)`` ordered low to high. The highest matching boundary wins.
FAMILY_BOUNDARIES: tuple[tuple[int, str], ...] = (
    (4, "legacy"),
    (107, "combat"),
    (393, "flattening"),
    (573, "light"),
    (755, "caves"),
    (759, "wild"),
    (763, "trails"),
    (764, "configuration"),
    (766, "components"),
    (767, "1.21"),
    (775, "26"),
)

_NAME_RE = re.compile(r"^\d+(?:\.\d+)*$")


@dataclass(frozen=True, slots=True)
class Version:
    """One Minecraft Java release (or data-key family).

    Attributes:
        key: ``minecraft-data`` data key (``"1.8"``, ``"1.20.4"``, ``"26.1"``).
        minecraft_version: Version string reported by the data files (``"1.8.8"`` for the 1.8 key).
        protocol: Protocol number (47 for 1.8.9).
        major_version: Version family key reported by the data (``"1.20"``).
        data_version: Numeric world data version from ``protocolVersions.json``.
        release_type: ``release``, ``snapshot`` or ``unknown``.
        family: Protocol family used by the adapter registry (``legacy``, ``configuration``, ...).
        name: User-facing name; defaults to the data-reported version.
    """

    key: str
    minecraft_version: str
    protocol: int
    major_version: str
    data_version: int = 0
    release_type: str = "unknown"
    family: str = ""
    name: str = ""

    @property
    def display_name(self) -> str:
        """User-facing release name."""
        return self.name or self.minecraft_version

    @property
    def data_key(self) -> str:
        """Alias for :attr:`key`."""
        return self.key

    @property
    def is_release(self) -> bool:
        """True when this is a full release (not a snapshot or pre-release)."""
        return self.release_type == "release"

    def supports(self, feature: str) -> bool:
        """Version-level feature lookup (delegates to :class:`Features`)."""
        from pyflayer.data.features import Features

        return Features.for_version(self.protocol).supports(feature)

    @classmethod
    def for_data_key(
        cls,
        key: str,
        *,
        minecraft_version: str,
        protocol: int,
        major_version: str,
    ) -> Version:
        """Build a version for a loaded data key, enriching it with registry metadata."""
        entry = _manifest_by_name().get(key)
        if entry is not None and int(entry.get("version", -1)) == protocol:
            base = _version_from_entry(entry)
            return Version(
                key=key,
                minecraft_version=minecraft_version,
                protocol=protocol,
                major_version=major_version,
                data_version=base.data_version,
                release_type=base.release_type,
                family=base.family,
                name=canonical_name(key) if key == "1.8" else base.name,
            )
        return cls(
            key=key,
            minecraft_version=minecraft_version,
            protocol=protocol,
            major_version=major_version,
            family=family_for_protocol(protocol),
            name=canonical_name(key),
        )

    @classmethod
    def from_name(cls, version: str) -> Version:
        """Resolve a release name or alias to a :class:`Version`."""
        entry = _entry_for_name(version)
        if entry is not None:
            return _version_from_entry(entry)
        key = version_key(version)
        if _NAME_RE.match(key):
            key = _data_key_for_name(key) or key
        return Version(
            key=key,
            minecraft_version=canonical_name(key),
            protocol=protocol_for(key),
            major_version=key,
            family=family_for_protocol(_protocol_for_key(key)),
            name=canonical_name(key),
        )

    @classmethod
    def from_protocol(cls, protocol: int, *, release_only: bool = True) -> Version:
        """Newest known version with ``protocol``.

        Raises:
            UnsupportedVersion: When no version advertises the protocol.
        """
        protocol = int(protocol)
        entries = [entry for entry in _manifest() if int(entry.get("version", -1)) == protocol]
        if release_only:
            releases = [entry for entry in entries if _release_type(entry) == "release"]
            entries = releases or entries
        if not entries:
            raise UnsupportedVersion(
                f"no known Minecraft version uses protocol {protocol}", protocol=protocol
            )
        # The manifest is newest-first.
        return _version_from_entry(entries[0])

    @classmethod
    def resolve(cls, version: str | int) -> Version:
        """Resolve a name, alias or protocol number."""
        if isinstance(version, int):
            return cls.from_protocol(version)
        entry = _entry_for_name(version)
        if entry is not None:
            return _version_from_entry(entry)
        return cls.from_name(version)

    def __str__(self) -> str:
        return self.display_name

    def __repr__(self) -> str:
        return (
            f"Version(name={self.display_name!r}, protocol={self.protocol}, "
            f"key={self.key!r}, family={self.family!r}, tier={self.release_type!r})"
        )


#: Backwards-compatible name: the loader used to expose ``VersionInfo``.
VersionInfo = Version


def canonical_name(key: str) -> str:
    """Canonical release name for a data key (``1.8`` → ``1.8.9``)."""
    if key == "1.8":
        return "1.8.9"
    return key


def normalize(version: str) -> str:
    """Normalize a user version string (``1.8.9`` -> ``1.8``) when an alias exists."""
    cleaned = version.strip()
    if cleaned.lower().startswith("pc-"):
        cleaned = cleaned[3:]
    return _ALIASES.get(cleaned, cleaned)


def version_key(version: str | int) -> str:
    """Return the ``minecraft-data`` data key for a version string or protocol number.

    Raises:
        UnsupportedVersion: When the version is unknown and cannot be parsed.
    """
    if isinstance(version, int):
        return version_for_protocol(version)
    key = normalize(version)
    data_keys = _data_keys()
    if key in data_keys:
        return key
    entry = _entry_for_name(key)
    if entry is not None:
        mapped = _data_key_for_entry(entry)
        if mapped is not None:
            return mapped
        return key
    if _NAME_RE.match(key):
        # Unknown patch/parent: accept the string and let the loader report missing data.
        return key
    raise UnsupportedVersion(f"cannot parse version {version!r}", version=version)


def parse_version(version: str) -> tuple[int, int, int]:
    """Parse ``x.y[.z]`` into a 3-tuple, padding the patch with zero.

    New year-based releases such as ``26.1`` parse as ``(26, 1, 0)``. This is only a convenience
    for sorting; the registry never infers facts from the tuple.
    """
    match = _NAME_RE.match(version.strip())
    if not match:
        raise UnsupportedVersion(f"cannot parse version {version!r}", version=version)
    parts = [int(part) for part in version.strip().split(".")]
    parts.extend([0] * (3 - len(parts)))
    return (parts[0], parts[1], parts[2])


def protocol_for(version: str | int) -> int:
    """Protocol number for a version string or number."""
    if isinstance(version, int):
        return version
    key = normalize(version)
    entry = _entry_for_name(key)
    if entry is not None:
        return int(entry.get("version", 0))
    protocol = _protocol_for_key(key)
    if protocol <= 0:
        raise UnsupportedVersion(f"no protocol mapping for {version!r}", version=version)
    return protocol


def version_for_protocol(protocol: int) -> str:
    """Data key used to load files for a protocol number.

    For 47 this is ``"1.8"``; note that this is not necessarily a release name. Use
    :meth:`Version.from_protocol` when a user-facing release is wanted.
    """
    protocol = int(protocol)
    for key in _data_keys():
        entry = _manifest_by_name().get(key)
        if entry is not None and int(entry.get("version", -1)) == protocol:
            return key
    for entry in _manifest():
        if int(entry.get("version", -1)) != protocol:
            continue
        mapped = _data_key_for_entry(entry)
        if mapped is not None:
            return mapped
        return str(entry.get("minecraftVersion", protocol))
    raise UnsupportedVersion(f"no version mapping for protocol {protocol}", protocol=protocol)


def family_for_protocol(protocol: int) -> str:
    """Protocol family name for a protocol number."""
    family = "pre-1.7"
    for minimum, name in FAMILY_BOUNDARIES:
        if protocol >= minimum:
            family = name
    return family


def available_versions(*, releases_only: bool = False) -> tuple[str, ...]:
    """Known version names, newest first."""
    names = [
        str(entry["minecraftVersion"])
        for entry in _manifest()
        if not releases_only or _release_type(entry) == "release"
    ]
    return tuple(names)


# --------------------------------------------------------------------------- internals


def _protocol_for_key(key: str) -> int:
    entry = _manifest_by_name().get(key)
    if entry is not None:
        return int(entry.get("version", 0))
    if _NAME_RE.match(key):
        return 0
    return 0


def _release_type(entry: dict[str, Any]) -> str:
    explicit = entry.get("releaseType")
    if explicit in {"release", "snapshot"}:
        return str(explicit)
    name = str(entry.get("minecraftVersion", ""))
    if re.search(r"[A-Za-z-]", name):
        return "snapshot"
    return "release"


def _entry_for_name(version: str) -> dict[str, Any] | None:
    name = version.strip()
    if name.lower().startswith("pc-"):
        name = name[3:]
    entry = _manifest_by_name().get(name)
    if entry is not None:
        return entry
    alias = _ALIASES.get(name)
    if alias is not None:
        return _manifest_by_name().get(alias)
    return None


def _version_from_entry(entry: dict[str, Any]) -> Version:
    name = str(entry.get("minecraftVersion", ""))
    key = _data_key_for_entry(entry) or name
    protocol = int(entry.get("version", 0))
    return Version(
        key=key,
        minecraft_version=name,
        protocol=protocol,
        major_version=str(entry.get("majorVersion", key.split(".")[0])),
        data_version=int(entry.get("dataVersion", 0)),
        release_type=_release_type(entry),
        family=family_for_protocol(protocol),
        name=canonical_name(key) if key == "1.8" else name,
    )


def _data_key_for_entry(entry: dict[str, Any]) -> str | None:
    name = str(entry.get("minecraftVersion", ""))
    data_keys = _data_keys()
    if name in data_keys:
        return name
    major = str(entry.get("majorVersion", ""))
    if major in data_keys:
        return major
    protocol = int(entry.get("version", -1))
    for key in data_keys:
        candidate = _manifest_by_name().get(key)
        if candidate is not None and int(candidate.get("version", -2)) == protocol:
            return key
    return None


def _data_key_for_name(name: str) -> str | None:
    if name in _data_keys():
        return name
    entry = _manifest_by_name().get(name)
    if entry is not None:
        return _data_key_for_entry(entry)
    return None


def _manifest() -> tuple[dict[str, Any], ...]:
    return _manifest_at(str(default_data_dir()))


@lru_cache(maxsize=4)
def _manifest_at(data_dir: str) -> tuple[dict[str, Any], ...]:
    path = Path(data_dir) / "pc" / "common" / "protocolVersions.json"
    try:
        raw = json.loads(path.read_bytes())
    except OSError as exc:
        raise DataError(
            "protocolVersions.json is missing; the version registry cannot be built",
            path=str(path),
            reason=str(exc),
        ) from exc
    except json.JSONDecodeError as exc:
        raise DataError("protocolVersions.json is not valid JSON", path=str(path)) from exc
    if not isinstance(raw, list):
        raise DataError("protocolVersions.json must contain an array", path=str(path))
    return tuple(entry for entry in raw if isinstance(entry, dict))


def _manifest_by_name() -> dict[str, dict[str, Any]]:
    return {str(entry.get("minecraftVersion", "")): entry for entry in _manifest()}


def _data_keys() -> frozenset[str]:
    return _data_keys_at(str(default_data_dir()))


@lru_cache(maxsize=4)
def _data_keys_at(data_dir: str) -> frozenset[str]:
    path = Path(data_dir) / "dataPaths.json"
    try:
        raw = json.loads(path.read_bytes())
    except (OSError, json.JSONDecodeError) as exc:
        raise DataError("cannot read dataPaths.json", path=str(path)) from exc
    pc = raw.get("pc") if isinstance(raw, dict) else None
    return frozenset(str(key) for key in pc) if isinstance(pc, dict) else frozenset()
