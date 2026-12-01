"""Resource gathering: find target blocks, walk to them and dig.

The gatherer is a thin coordinator over ``bot.find_blocks`` and the action scheduler. It does not
send packets itself, so survival, combat and commands can preempt it normally.

Examples:
    >>> miner = Gatherer(bot, targets=("coal_ore", "iron_ore"), radius=32)
    >>> result = await miner.run()
    >>> result.mined, result.stopped
"""

from __future__ import annotations

import inspect
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from pyflayer.actions import Priority
from pyflayer.errors import ActionError, NoPath
from pyflayer.models import BlockPos, Vec3
from pyflayer.pathfinder import GoalGetToBlock

if TYPE_CHECKING:
    from pyflayer.bot.bot import Bot

__all__ = ["GatherResult", "Gatherer"]

DEFAULT_TARGETS = (
    "coal_ore",
    "iron_ore",
    "gold_ore",
    "diamond_ore",
    "emerald_ore",
    "lapis_ore",
    "redstone_ore",
    "log",
)


@dataclass(frozen=True, slots=True)
class GatherResult:
    """Outcome of one gathering run.

    Attributes:
        mined: Blocks that were successfully dug.
        skipped: Target positions that could not be reached or dug.
        stopped: Why the run ended: ``"limit"``, ``"no_targets"``, ``"dead"`` or ``"disconnected"``.
    """

    mined: tuple[BlockPos, ...] = ()
    skipped: tuple[BlockPos, ...] = field(default=())
    stopped: str = "no_targets"

    @property
    def count(self) -> int:
        """Number of blocks mined."""
        return len(self.mined)


class Gatherer:
    """Repeatedly mine the nearest matching blocks.

    Args:
        bot: Bot with ``position``, ``find_blocks``, ``actions`` and ``world``.
        targets: Block names to mine. A single string is accepted.
        radius: Search radius in blocks, passed to ``find_blocks``.
        max_blocks: Stop after this many blocks (``None`` runs until no targets remain).
        reach: Maximum distance at which a block is dug; farther blocks are approached first.
        search_count: How many candidates to request per target name per scan.
        priority: Scheduler priority for movement and digging.
        on_block: Optional ``callback(pos)`` called after each successful dig; may be async.

    Notes:
        Unreachable blocks are added to ``skipped`` and the run continues with the next candidate.
        A complete run returns a :class:`GatherResult` rather than raising; inspect ``stopped``.
    """

    def __init__(
        self,
        bot: Bot,
        *,
        targets: str | Iterable[str] = DEFAULT_TARGETS,
        radius: float = 32.0,
        max_blocks: int | None = None,
        reach: float = 4.0,
        search_count: int = 8,
        priority: Priority = Priority.WORK,
        on_block: Any = None,
    ) -> None:
        if isinstance(targets, str):
            targets = (targets,)
        self.bot = bot
        self.targets = tuple(targets)
        if not self.targets:
            raise ValueError("at least one target block is required")
        if radius <= 0:
            raise ValueError("radius must be positive")
        if reach <= 0:
            raise ValueError("reach must be positive")
        if max_blocks is not None and max_blocks < 1:
            raise ValueError("max_blocks must be positive or None")
        self.radius = float(radius)
        self.max_blocks = max_blocks
        self.reach = float(reach)
        self.search_count = max(1, search_count)
        self.priority = priority
        self.on_block = on_block

    # ------------------------------------------------------------------ public API
    async def run(self) -> GatherResult:
        """Run until the limit, no targets, death or disconnect."""
        mined: list[BlockPos] = []
        skipped: set[BlockPos] = set()
        while True:
            if getattr(self.bot, "dead", False):
                return GatherResult(tuple(mined), tuple(skipped), "dead")
            if getattr(self.bot, "connected", True) is False:
                return GatherResult(tuple(mined), tuple(skipped), "disconnected")
            if self.max_blocks is not None and len(mined) >= self.max_blocks:
                return GatherResult(tuple(mined), tuple(skipped), "limit")
            target = self._next_target(skipped)
            if target is None:
                return GatherResult(tuple(mined), tuple(skipped), "no_targets")
            try:
                await self.mine(target)
            except (ActionError, NoPath):
                skipped.add(target)
                continue
            mined.append(target)
            if self.on_block is not None:
                result = self.on_block(target)
                if inspect.isawaitable(result):
                    await result

    async def mine(self, pos: BlockPos) -> None:
        """Approach and dig one block.

        Raises:
            ActionError: The scheduler, pathfinder or dig action failed.
            NoPath: No route to the block.
        """
        position = getattr(self.bot, "position", None)
        if position is not None and position.distance_to(pos.to_vec3()) > self.reach:
            await self.bot.actions.goto(GoalGetToBlock(pos), priority=self.priority)
        await self.bot.actions.dig(pos, priority=self.priority)

    def next_target(self, *, skipped: Iterable[BlockPos] = ()) -> BlockPos | None:
        """Return the nearest visible target without mining it."""
        return self._next_target(set(skipped))

    # ------------------------------------------------------------------ internals
    def _next_target(self, skipped: set[BlockPos]) -> BlockPos | None:
        position = getattr(self.bot, "position", None) or Vec3(0.0, 0.0, 0.0)
        best: tuple[float, BlockPos] | None = None
        for name in self.targets:
            try:
                candidates = self.bot.find_blocks(name, within=self.radius, count=self.search_count)
            except Exception:
                continue
            for candidate in candidates:
                if candidate in skipped:
                    continue
                distance = position.distance_to(candidate.to_vec3())
                if best is None or distance < best[0]:
                    best = (distance, candidate)
        return best[1] if best is not None else None
