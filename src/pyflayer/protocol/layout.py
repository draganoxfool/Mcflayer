"""Version-dependent login and client packet layouts.

The protocol client needs a small number of fields that are version-specific but do not need the
Bot/world adapter layer. Keeping them here preserves the layer contract: protocol code never
imports ``pyflayer.world`` or ``pyflayer.versions``.
"""

from __future__ import annotations

import time
import uuid as _uuid

from pyflayer.data.loader import McData

__all__ = [
    "chat_fields",
    "client_command_fields",
    "login_start_fields",
    "settings_fields",
]


def login_start_fields(
    mc: McData, username: str, uuid: str | None = None
) -> dict[str, object]:
    """Serverbound Login Start fields for the loaded protocol."""
    if mc.features.login_start_uuid:
        if uuid is None:
            raise ValueError("modern login requires a player UUID")
        return {"username": username, "playerUUID": _uuid.UUID(str(uuid))}
    return {"username": username}


def settings_fields(mc: McData) -> dict[str, object]:
    """Client Settings fields for configuration or play."""
    fields: dict[str, object] = {
        "locale": "en_US",
        "viewDistance": 2,
        "chatFlags": 0,
        "chatColors": True,
        "skinParts": 0x7F,
    }
    if mc.features.protocol >= 340:
        fields["mainHand"] = 1
    if mc.features.protocol >= 764:
        fields.update(
            {
                "enableTextFiltering": False,
                "enableServerListing": True,
            }
        )
    if mc.features.protocol >= 775:
        fields["particleStatus"] = "all"
    return fields


def chat_fields(mc: McData, message: str) -> dict[str, object]:
    """Serverbound chat fields for this protocol."""
    if not mc.features.modern_chat:
        return {"message": message}
    fields: dict[str, object] = {
        "message": message,
        "timestamp": int(time.time() * 1000),
        "salt": 0,
        "signature": None,
        "offset": 0,
        "acknowledged": b"\x00\x00\x00",
    }
    if mc.features.protocol >= 775:
        fields["checksum"] = 0
    return fields


def client_command_fields(mc: McData, action: str) -> dict[str, object]:
    """Serverbound Client Command fields for an action name."""
    if mc.features.teleport_confirm:
        return {"actionId": action}
    return {"payload": action}
