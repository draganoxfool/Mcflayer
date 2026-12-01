"""Generated protocol codecs (do not edit)."""

from __future__ import annotations

from importlib import import_module
from types import ModuleType

MODULES: dict[str, dict[str, str]] = {'handshaking': {'toServer': 'handshaking_toServer'}, 'status': {'toClient': 'status_toClient', 'toServer': 'status_toServer'}, 'login': {'toClient': 'login_toClient', 'toServer': 'login_toServer'}, 'play': {'toClient': 'play_toClient', 'toServer': 'play_toServer'}}


def module_for(state: str, direction: str) -> ModuleType:
    return import_module(f".{MODULES[state][direction]}", __package__)
