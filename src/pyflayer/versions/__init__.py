"""Version-family adapters and server version detection.

The public entry points are :func:`adapter_for` (pick the hand-written family adapter for a
loaded data snapshot) and :func:`resolve_server_status` (map a status ping to a supported version
or raise a clear, actionable error).
"""

from __future__ import annotations

from pyflayer.data.loader import McData
from pyflayer.data.versions import Version
from pyflayer.errors import UnsupportedFeatureError, UnsupportedVersion
from pyflayer.versions.base import BlockChange, PhysicsProfile, VersionAdapter
from pyflayer.versions.modern import ModernAdapter, V1_20_4Adapter, V26_1Adapter
from pyflayer.versions.tiers import Tier, require_tier, supported_versions, tier_for
from pyflayer.versions.v1_8 import V1_8Adapter
from pyflayer.versions.v1_12 import V1_12Adapter

__all__ = [
    "ADAPTERS",
    "BlockChange",
    "ModernAdapter",
    "PhysicsProfile",
    "Tier",
    "V1_8Adapter",
    "V1_12Adapter",
    "V1_20_4Adapter",
    "V26_1Adapter",
    "VersionAdapter",
    "adapter_for",
    "require_tier",
    "resolve_server_status",
    "supported_versions",
    "tier_for",
]

#: Protocol family -> adapter class. Adding a version starts by adding its family here.
ADAPTERS: dict[str, type[VersionAdapter]] = {
    "legacy": V1_8Adapter,
    "combat": V1_12Adapter,
    "configuration": V1_20_4Adapter,
    "26": V26_1Adapter,
}


def adapter_for(mc: McData) -> VersionAdapter:
    """Return the adapter for a loaded version, or raise if no family is implemented."""
    family = mc.version.family
    adapter = ADAPTERS.get(family)
    if adapter is None:
        raise UnsupportedFeatureError(
            f"{family} play adapter",
            mc.version.display_name,
            tier=tier_for(mc.version),
            family=family,
            reason=f"implemented families: {sorted(ADAPTERS)}",
        )
    return adapter(mc)


def resolve_server_status(status: object) -> Version:
    """Map a :class:`~pyflayer.protocol.status.ServerStatus` to a usable version.

    Raises:
        UnsupportedVersion: The protocol is unknown, has no vendored data, or has no implemented
            adapter. The error lists the reported version and the supported versions.
    """
    reported_protocol = int(getattr(status, "protocol", 0))
    reported_name = str(getattr(status, "version_name", "unknown"))
    try:
        version = Version.from_protocol(reported_protocol)
    except UnsupportedVersion as exc:
        raise UnsupportedVersion(
            "server reports an unknown protocol version",
            reported_version=reported_name,
            reported_protocol=reported_protocol,
            supported=supported_versions(),
        ) from exc
    try:
        mc = McData.load(version.key)
    except UnsupportedVersion as exc:
        raise UnsupportedVersion(
            "server reports a version whose data is not installed",
            reported_version=reported_name,
            reported_protocol=reported_protocol,
            resolved_version=version.display_name,
            supported=supported_versions(),
        ) from exc
    if mc.version.family not in ADAPTERS:
        raise UnsupportedVersion(
            "server reports a version with no implemented adapter",
            reported_version=reported_name,
            reported_protocol=reported_protocol,
            resolved_version=version.display_name,
            family=mc.version.family,
            supported=supported_versions(),
        )
    return mc.version
