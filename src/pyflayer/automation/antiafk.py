"""Anti-AFK keep-alive behaviour for servers that kick idle players.

The helper submits tiny scheduler actions instead of writing controls directly, so it cooperates
with pathfinding, mining and combat. When another action owns movement or look, the jiggle is
skipped rather than fighting for the lease.

Examples:
    >>> afk = AntiAFK(bot, interval=45.0)
    >>> afk.start()
    >>> ...
    >>> await afk.stop()
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import random
from typing import TYPE_CHECKING, Any, Literal

from pyflayer.actions import Action, Priority, Resource
from pyflayer.actions.base import Lease, OnPreempt
from pyflayer.errors import ActionError

if TYPE_CHECKING:
    from collections.abc import Iterable

    from pyflayer.bot.bot import Bot

__all__ = ["AntiAFK", "Jiggle"]

JiggleKind = Literal["look", "jump", "walk"]


class Jiggle(Action[None]):
    """A one-shot idle movement or look change.

    Args:
        kind: ``"look"`` rotates by ``yaw_delta``, ``"jump"`` jumps once, ``"walk"`` walks
            forward briefly.
        yaw_delta: Degrees added to the current yaw for ``kind="look"``.
        walk_ticks: Physics ticks to hold forward movement for ``kind="walk"``.
    """

    resources = Resource.MOVEMENT | Resource.LOOK
    name = "jiggle"
    on_preempt = OnPreempt.ABORT

    def __init__(
        self,
        kind: JiggleKind = "look",
        *,
        yaw_delta: float = 20.0,
        walk_ticks: int = 4,
    ) -> None:
        self.kind = kind
        self.yaw_delta = yaw_delta
        self.walk_ticks = max(1, walk_ticks)

    async def run(self, lease: Lease) -> None:
        host: Any = lease.scheduler.host
        if self.kind == "jump":
            lease.jump()
            return
        if self.kind == "walk":
            lease.controls.set(forward=0.25)
            try:
                await host.clock.sleep(self.walk_ticks / 20.0)
            finally:
                if not lease.revoked:
                    lease.controls.stop()
            return
        current = float(getattr(host, "yaw", 0.0) or 0.0)
        lease.look((current + self.yaw_delta) % 360.0, float(getattr(host, "pitch", 0.0) or 0.0))


class AntiAFK:
    """Periodically submit small actions so the server does not mark the bot idle.

    Args:
        bot: The bot to keep alive.
        interval: Base seconds between actions.
        actions: Kinds to cycle through. Defaults to look, jump and walk.
        priority: Scheduler priority. ``IDLE`` only runs when nothing else owns the controls.
        jitter: Fractional random jitter added to each interval (``0.2`` means ±20%).
        rng: Injected random source for deterministic tests.
        when: Optional predicate called before each action; return ``False`` to skip.

    The loop is pure asyncio and uses the bot's injected clock, so ``FakeClock`` can drive it in
    tests. It stops cleanly with :meth:`stop` or ``async with``.
    """

    def __init__(
        self,
        bot: Bot,
        *,
        interval: float = 45.0,
        actions: Iterable[JiggleKind] = ("look", "jump", "walk"),
        priority: Priority = Priority.IDLE,
        jitter: float = 0.2,
        rng: random.Random | None = None,
        when: Any = None,
    ) -> None:
        if interval <= 0:
            raise ValueError("interval must be positive")
        if jitter < 0:
            raise ValueError("jitter cannot be negative")
        self.bot = bot
        self.interval = float(interval)
        self.actions = tuple(actions) or ("look",)
        for kind in self.actions:
            if kind not in {"look", "jump", "walk"}:
                raise ValueError(f"unknown anti-AFK action: {kind!r}")
        self.priority = priority
        self.jitter = float(jitter)
        self.rng = rng or random.Random()
        self.when = when
        self._task: asyncio.Task[None] | None = None
        self._index = 0
        self._runs = 0

    # ------------------------------------------------------------------ lifecycle
    @property
    def running(self) -> bool:
        """True while the background loop is alive."""
        return self._task is not None and not self._task.done()

    @property
    def runs(self) -> int:
        """Number of jiggles submitted so far."""
        return self._runs

    def start(self) -> None:
        """Start the background loop.

        Raises:
            RuntimeError: If the loop is already running or no event loop is running.
        """
        if self.running:
            raise RuntimeError("anti-AFK loop is already running")
        self._task = asyncio.get_running_loop().create_task(self._loop(), name="pyflayer-antiafk")

    async def stop(self) -> None:
        """Stop the loop and wait for it to finish. Idempotent."""
        task = self._task
        self._task = None
        if task is None:
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task

    async def __aenter__(self) -> AntiAFK:
        self.start()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        del exc_type, exc, tb
        await self.stop()

    # ------------------------------------------------------------------ behaviour
    async def run_once(self) -> bool:
        """Submit one jiggle immediately.

        Returns ``True`` when an action was submitted, ``False`` when skipped because the bot is
        not connected, ``when`` returned false, or another action owns the resources.
        """
        if not getattr(self.bot, "connected", True):
            return False
        if self.when is not None:
            verdict = self.when(self.bot)
            if inspect.isawaitable(verdict):
                verdict = await verdict
            if not verdict:
                return False
        kind = self.actions[self._index % len(self.actions)]
        self._index += 1
        try:
            handle = self.bot.actions.run(Jiggle(kind), priority=self.priority, preempt=False)
            await handle
        except ActionError:
            return False
        self._runs += 1
        return True

    async def _loop(self) -> None:
        while True:
            delay = self.interval * (1.0 + self.rng.uniform(-self.jitter, self.jitter))
            await self.bot.clock.sleep(max(0.05, delay))
            with contextlib.suppress(ActionError):
                await self.run_once()
