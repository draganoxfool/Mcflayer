"""Lobby and proxy navigation for networks with server selectors and queues.

Different networks use different commands and messages, so every pattern and command is
configurable. The navigator waits on chat lines, resends a queue command when asked, and reports a
structured result instead of raising on timeout.

Examples:
    >>> nav = LobbyNavigator(bot, server_command="/server {server}")
    >>> result = await nav.join("skyblock")
    >>> if not result.joined:
    ...     print(result.reason)
"""

from __future__ import annotations

import asyncio
import contextlib
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from re import Pattern
from typing import TYPE_CHECKING

from pyflayer.events import ChatEvent

if TYPE_CHECKING:
    from pyflayer.bot.bot import Bot

__all__ = ["LobbyNavigator", "LobbyResult"]

DEFAULT_READY = (
    r"joined",
    r"connected to",
    r"sent you to",
    r"welcome to",
    r"you are now",
)
DEFAULT_QUEUE = (
    r"queue",
    r"position \d+",
    r"in line",
)


@dataclass(frozen=True, slots=True)
class LobbyResult:
    """Outcome of :meth:`LobbyNavigator.join`.

    Attributes:
        joined: True when a ready message was seen.
        server: The requested server name.
        reason: ``"ready"``, ``"timeout"`` or ``"disconnected"``.
        messages: Chat lines observed while waiting (most recent last).
    """

    joined: bool
    server: str
    reason: str
    messages: tuple[str, ...] = field(default=())


def _compile(patterns: Iterable[str | Pattern[str]]) -> tuple[Pattern[str], ...]:
    return tuple(
        re.compile(pattern, re.IGNORECASE) if isinstance(pattern, str) else pattern
        for pattern in patterns
    )


class LobbyNavigator:
    """Send a server-select command and wait for the target server.

    Args:
        bot: Bot whose ``send_command``, ``wait_for`` and ``connected`` are used.
        server_command: Command template. ``{server}`` is replaced; a leading slash is optional.
        ready_patterns: Regexes that mean the transfer succeeded.
        queue_patterns: Regexes that mean the bot is queued.
        enqueue_command: Command sent again when a queue line is seen (``None`` disables it).
        timeout: Default seconds to wait for a ready message.

    Notes:
        Patterns are searched case-insensitively in ``ChatMessage.content``. A server that uses a
        GUI selector instead of chat commands will not work with this helper.
    """

    def __init__(
        self,
        bot: Bot,
        *,
        server_command: str = "/server {server}",
        ready_patterns: Iterable[str | Pattern[str]] = DEFAULT_READY,
        queue_patterns: Iterable[str | Pattern[str]] = DEFAULT_QUEUE,
        enqueue_command: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        if "{server}" not in server_command:
            raise ValueError("server_command must contain '{server}'")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.bot = bot
        self.server_command = server_command
        self.ready_patterns = _compile(ready_patterns)
        self.queue_patterns = _compile(queue_patterns)
        self.enqueue_command = enqueue_command
        self.timeout = float(timeout)

    def is_ready(self, text: str) -> bool:
        """True when ``text`` matches a ready pattern."""
        return any(pattern.search(text) for pattern in self.ready_patterns)

    def is_queued(self, text: str) -> bool:
        """True when ``text`` matches a queue pattern."""
        return any(pattern.search(text) for pattern in self.queue_patterns)

    async def join(
        self,
        server: str,
        *,
        timeout: float | None = None,  # noqa: ASYNC109 - public option
    ) -> LobbyResult:
        """Send the server-select command and wait for readiness.

        Returns:
            A :class:`LobbyResult`; timeouts and disconnects set ``joined=False``.
        """
        command = self.server_command.replace("{server}", server)
        await self.bot.send_command(command)
        return await self.wait_until_ready(server, timeout=timeout)

    async def wait_until_ready(
        self,
        server: str = "",
        *,
        timeout: float | None = None,  # noqa: ASYNC109 - public option
    ) -> LobbyResult:
        """Wait for a ready line without sending a command."""
        limit = self.timeout if timeout is None else float(timeout)
        if limit <= 0:
            raise ValueError("timeout must be positive")
        deadline = float(self.bot.clock.monotonic()) + limit
        messages: list[str] = []
        queue: asyncio.Queue[ChatEvent] = asyncio.Queue(maxsize=256)

        def listener(event: ChatEvent) -> None:
            if queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            queue.put_nowait(event)

        subscription = self.bot.events.subscribe(ChatEvent, listener, owner=self)
        try:
            while True:
                remaining = deadline - float(self.bot.clock.monotonic())
                if remaining <= 0:
                    return LobbyResult(False, server, "timeout", tuple(messages))
                if getattr(self.bot, "connected", True) is False:
                    return LobbyResult(False, server, "disconnected", tuple(messages))
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=min(remaining, limit))
                except TimeoutError:
                    return LobbyResult(False, server, "timeout", tuple(messages))
                text = event.message.content
                messages.append(text)
                if self.is_ready(text):
                    return LobbyResult(True, server, "ready", tuple(messages))
                if self.enqueue_command and self.is_queued(text):
                    await self.bot.send_command(self.enqueue_command)
        finally:
            self.bot.events.unsubscribe(subscription)
