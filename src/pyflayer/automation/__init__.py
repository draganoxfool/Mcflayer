"""High-level server-bot behaviours built on the public bot, action and event APIs.

Modules:

* :mod:`~pyflayer.automation.antiafk` — keep-alive jiggles for idle-kick servers.
* :mod:`~pyflayer.automation.chat` — regex chat triggers with cooldowns and one-shot rules.
* :mod:`~pyflayer.automation.gather` — find, approach and mine resource blocks.
* :mod:`~pyflayer.automation.lobby` — server-selector and queue navigation.
* :mod:`~pyflayer.automation.combat` — nearby-mob combat and simple farming.

Everything here coordinates existing actions; it never sends movement packets directly.

Examples:
    >>> from pyflayer.automation import AntiAFK, ChatAutomation, Gatherer
"""

from __future__ import annotations

from pyflayer.automation.antiafk import AntiAFK, Jiggle
from pyflayer.automation.chat import ChatAutomation, ChatTrigger
from pyflayer.automation.combat import CombatResult, MobFarmer
from pyflayer.automation.gather import Gatherer, GatherResult
from pyflayer.automation.lobby import LobbyNavigator, LobbyResult

__all__ = [
    "AntiAFK",
    "ChatAutomation",
    "ChatTrigger",
    "CombatResult",
    "GatherResult",
    "Gatherer",
    "Jiggle",
    "LobbyNavigator",
    "LobbyResult",
    "MobFarmer",
]
