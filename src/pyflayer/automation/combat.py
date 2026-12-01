"""Combat and simple mob farming.

The farmer selects nearby hostile mobs, walks into reach and attacks with the scheduler's combat
priority. It never attacks players unless explicitly allowed, and it stops on death or disconnect.

Examples:
    >>> farm = MobFarmer(bot, mobs=("zombie", "skeleton"))
    >>> result = await farm.run()
    >>> print(result.kills, result.stopped)
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from pyflayer.actions import Priority
from pyflayer.errors import ActionError, NoPath
from pyflayer.pathfinder import GoalFollow

if TYPE_CHECKING:
    from pyflayer.bot.bot import Bot
    from pyflayer.world.entities import Entity

__all__ = ["CombatResult", "MobFarmer"]

DEFAULT_MOBS = (
    "zombie",
    "husk",
    "skeleton",
    "stray",
    "wither_skeleton",
    "spider",
    "cave_spider",
    "creeper",
    "enderman",
    "witch",
    "slime",
    "magma_cube",
    "silverfish",
    "blaze",
)


@dataclass(frozen=True, slots=True)
class CombatResult:
    """Outcome of one :class:`MobFarmer` run.

    Attributes:
        kills: Targets that disappeared after being attacked.
        attacks: Attack actions submitted.
        stopped: ``"limit"``, ``"no_targets"``, ``"dead"`` or ``"disconnected"``.
        targets: Entity ids the farmer engaged.
    """

    kills: int = 0
    attacks: int = 0
    stopped: str = "no_targets"
    targets: tuple[int, ...] = field(default=())


class MobFarmer:
    """Fight nearby mobs until a limit, no targets, death or disconnect.

    Args:
        bot: Bot with ``entities``, ``actions``, ``position`` and ``clock``.
        mobs: Entity type names to attack. A single string is accepted.
        radius: Search radius for targets in blocks.
        attack_reach: Maximum attack distance.
        max_kills: Stop after this many kills (``None`` runs until no targets remain).
        attack_interval: Seconds between swings (1.8 cooldown is about 0.6 s).
        allow_players: Also attack player entities. Off by default.
        priority: Scheduler priority for approach movement.
        requip: Optional item name to equip before fighting.

    Notes:
        If a target cannot be reached, it is ignored and the farmer moves on. A target that is still
        alive after ``max_attacks`` swings is also ignored for this run.
    """

    def __init__(
        self,
        bot: Bot,
        *,
        mobs: str | Iterable[str] = DEFAULT_MOBS,
        radius: float = 16.0,
        attack_reach: float = 3.2,
        max_kills: int | None = None,
        attack_interval: float = 0.65,
        allow_players: bool = False,
        priority: Priority = Priority.COMBAT,
        requip: str | None = None,
        max_attacks: int = 40,
    ) -> None:
        if isinstance(mobs, str):
            mobs = (mobs,)
        self.bot = bot
        self.mobs = frozenset(name.lower().removeprefix("minecraft:") for name in mobs)
        if radius <= 0:
            raise ValueError("radius must be positive")
        if attack_reach <= 0:
            raise ValueError("attack_reach must be positive")
        if max_kills is not None and max_kills < 1:
            raise ValueError("max_kills must be positive or None")
        if attack_interval < 0:
            raise ValueError("attack_interval cannot be negative")
        if max_attacks < 1:
            raise ValueError("max_attacks must be positive")
        self.radius = float(radius)
        self.attack_reach = float(attack_reach)
        self.max_kills = max_kills
        self.attack_interval = float(attack_interval)
        self.allow_players = allow_players
        self.priority = priority
        self.requip = requip
        self.max_attacks = max_attacks

    # ------------------------------------------------------------------ public API
    async def run(self) -> CombatResult:
        """Engage targets until one of the stop conditions is reached."""
        if self.requip is not None:
            with contextlib.suppress(ActionError):
                await self.bot.actions.equip(self.requip, priority=self.priority)
        killed = attacked = 0
        engaged: list[int] = []
        avoided: set[int] = set()
        while True:
            if getattr(self.bot, "dead", False):
                return CombatResult(killed, attacked, "dead", tuple(engaged))
            if getattr(self.bot, "connected", True) is False:
                return CombatResult(killed, attacked, "disconnected", tuple(engaged))
            if self.max_kills is not None and killed >= self.max_kills:
                return CombatResult(killed, attacked, "limit", tuple(engaged))
            target = self._select(avoided)
            if target is None:
                return CombatResult(killed, attacked, "no_targets", tuple(engaged))
            if target.entity_id not in engaged:
                engaged.append(target.entity_id)
            try:
                if self._distance(target) > self.attack_reach:
                    await self._approach(target)
                killed_now, swings = await self._fight(target)
            except (ActionError, NoPath):
                avoided.add(target.entity_id)
                continue
            attacked += swings
            if killed_now:
                killed += 1
            else:
                avoided.add(target.entity_id)

    async def attack_nearest(self) -> Entity | None:
        """Attack the nearest valid target once, returning it (or ``None``)."""
        target = self._select(set())
        if target is None:
            return None
        if self._distance(target) > self.attack_reach:
            await self._approach(target)
        await self.bot.actions.attack(target, reach=self.attack_reach)
        return target

    # ------------------------------------------------------------------ internals
    def _select(self, avoided: set[int]) -> Entity | None:
        position = getattr(self.bot, "position", None)
        if position is None:
            return None
        best: tuple[float, Entity] | None = None
        for entity in self.bot.entities.all():
            if entity.entity_id in avoided:
                continue
            if entity.is_player and not self.allow_players:
                continue
            name = (entity.type_name or "").lower().removeprefix("minecraft:")
            if not self.allow_players and name not in self.mobs:
                continue
            distance = position.distance_to(entity.position)
            if distance > self.radius:
                continue
            if best is None or distance < best[0]:
                best = (distance, entity)
        return best[1] if best is not None else None

    def _distance(self, entity: Entity) -> float:
        position = getattr(self.bot, "position", None)
        return 0.0 if position is None else position.distance_to(entity.position)

    async def _approach(self, entity: Entity) -> None:
        goal = GoalFollow(lambda: entity.block_pos, distance=max(1.0, self.attack_reach - 1.0))
        await self.bot.actions.goto(goal, priority=self.priority)

    async def _fight(self, entity: Entity) -> tuple[bool, int]:
        swings = 0
        while swings < self.max_attacks:
            if getattr(self.bot, "dead", False):
                return False, swings
            current = self.bot.entities.get(entity.entity_id)
            if current is None:
                return True, swings
            if self._distance(current) > self.attack_reach + 0.75:
                await self._approach(current)
                if self._distance(current) > self.attack_reach + 0.75:
                    return False, swings
            await self.bot.actions.attack(current, reach=self.attack_reach)
            swings += 1
            await self.bot.clock.sleep(self.attack_interval)
        return self.bot.entities.get(entity.entity_id) is None, swings
