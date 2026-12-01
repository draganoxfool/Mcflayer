"""Regex chat triggers for server bots.

Use this for welcome messages, captcha prompts, queue notices and plugin-specific text. The helper
subscribes to :class:`~pyflayer.events.catalog.ChatEvent` and supports cooldowns, one-shot triggers
and async callbacks. It can also be used as a decorator.

Examples:
    >>> chat = ChatAutomation(bot)
    >>> chat.start()
    >>> @chat.on(r"welcome,? (?P<name>\\w+)")
    ... async def welcome(event, match):
    ...     await bot.chat(f"hi {match['name']}")
"""

from __future__ import annotations

import contextlib
import inspect
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from re import Pattern
from typing import TYPE_CHECKING, Any

from pyflayer.events import ChatEvent

if TYPE_CHECKING:
    from pyflayer.bot.bot import Bot

__all__ = ["ChatAutomation", "ChatTrigger"]

Callback = Callable[[ChatEvent, "re.Match[str]"], Any]


@dataclass(slots=True)
class ChatTrigger:
    """One regex rule owned by :class:`ChatAutomation`.

    Attributes:
        pattern: Compiled regular expression searched in ``event.message.content``.
        callback: Called as ``callback(event, match)``; may be sync or async.
        once: Remove the trigger after its first match.
        cooldown: Minimum seconds between matches.
        name: Diagnostic name; defaults to the pattern text.
        active: Set to ``False`` to disable without removing it.
    """

    pattern: Pattern[str]
    callback: Callback
    once: bool = False
    cooldown: float = 0.0
    name: str = ""
    active: bool = True
    _last_match: float | None = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if not self.name:
            self.name = self.pattern.pattern


class ChatAutomation:
    """Route chat lines to regex callbacks.

    Args:
        bot: Bot whose ``events`` and ``chat`` are used.
        ignore_self: Ignore lines whose sender is the bot's own username.
    """

    def __init__(self, bot: Bot, *, ignore_self: bool = True) -> None:
        self.bot = bot
        self.ignore_self = ignore_self
        self.triggers: list[ChatTrigger] = []
        self._subscription: Any = None
        self._started = False

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        """Subscribe to chat events. Idempotent."""
        if self._started:
            return
        self._subscription = self.bot.events.subscribe(
            ChatEvent, self._on_chat, owner=self, priority=0
        )
        self._started = True

    def stop(self) -> None:
        """Unsubscribe from chat events. Idempotent."""
        if self._subscription is not None:
            self.bot.events.unsubscribe(self._subscription)
            self._subscription = None
        self._started = False

    @property
    def running(self) -> bool:
        """True between :meth:`start` and :meth:`stop`."""
        return self._started

    def __enter__(self) -> ChatAutomation:
        self.start()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        del exc_type, exc, tb
        self.stop()

    # ------------------------------------------------------------------ rules
    def on(
        self,
        pattern: str | Pattern[str],
        callback: Callback | None = None,
        *,
        once: bool = False,
        cooldown: float = 0.0,
        name: str | None = None,
        flags: int = re.IGNORECASE,
    ) -> ChatTrigger | Callable[[Callback], ChatTrigger]:
        """Add a trigger, directly or as a decorator.

        Args:
            pattern: Regex searched in the message content.
            callback: ``callback(event, match)``. Omit to use the returned decorator.
            once: Remove after the first match.
            cooldown: Minimum seconds between matches for this rule.
            name: Diagnostic name.
            flags: Regex flags used when ``pattern`` is a string.

        Returns:
            The created :class:`ChatTrigger`, or a decorator when ``callback`` is omitted.

        Raises:
            ValueError: If ``cooldown`` is negative.
        """
        if cooldown < 0:
            raise ValueError("cooldown cannot be negative")
        compiled = re.compile(pattern, flags) if isinstance(pattern, str) else pattern

        def register(func: Callback) -> ChatTrigger:
            trigger = ChatTrigger(
                compiled,
                func,
                once=once,
                cooldown=cooldown,
                name=name or compiled.pattern,
            )
            self.triggers.append(trigger)
            return trigger

        if callback is None:
            return register
        return register(callback)

    def add(
        self,
        pattern: str | Pattern[str],
        callback: Callback,
        *,
        once: bool = False,
        cooldown: float = 0.0,
        name: str | None = None,
        flags: int = re.IGNORECASE,
    ) -> ChatTrigger:
        """Add a trigger with an explicit callback."""
        result = self.on(
            pattern,
            callback,
            once=once,
            cooldown=cooldown,
            name=name,
            flags=flags,
        )
        assert isinstance(result, ChatTrigger)
        return result

    def remove(self, trigger: ChatTrigger) -> None:
        """Remove a trigger; unknown triggers are ignored."""
        with contextlib.suppress(ValueError):
            self.triggers.remove(trigger)
        trigger.active = False

    def clear(self) -> None:
        """Remove every trigger."""
        for trigger in self.triggers:
            trigger.active = False
        self.triggers.clear()

    # ------------------------------------------------------------------ dispatch
    async def _on_chat(self, event: ChatEvent) -> None:
        message = event.message
        if self.ignore_self and message.sender:
            username = getattr(self.bot, "username", None)
            if username and message.sender.lower() == str(username).lower():
                return
        for trigger in tuple(self.triggers):
            if not trigger.active:
                continue
            match = trigger.pattern.search(message.content)
            if match is None:
                continue
            if trigger.cooldown:
                now = float(self.bot.clock.monotonic())
                if trigger._last_match is not None and now - trigger._last_match < trigger.cooldown:
                    continue
                trigger._last_match = now
            if trigger.once:
                self.remove(trigger)
            result = trigger.callback(event, match)
            if inspect.isawaitable(result):
                await result

    async def wait_for_match(
        self,
        pattern: str | Pattern[str],
        *,
        timeout: float | None = None,  # noqa: ASYNC109 - public timeout option
        flags: int = re.IGNORECASE,
    ) -> re.Match[str]:
        """Wait for the next message matching ``pattern`` and return the match.

        Raises:
            TimeoutError: When ``timeout`` elapses first.
        """
        compiled = re.compile(pattern, flags) if isinstance(pattern, str) else pattern
        event = await self.bot.wait_for(
            ChatEvent,
            check=lambda candidate: compiled.search(candidate.message.content) is not None,
            timeout=timeout,
        )
        match = compiled.search(event.message.content)
        assert match is not None
        return match

    async def handle(self, event: ChatEvent) -> None:
        """Run the rules for one event without a subscription (useful in tests)."""
        await self._on_chat(event)
