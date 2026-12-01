"""Connect a bot and print chat lines until you press Ctrl+C.

Usage:
    python examples/chat_bot.py <host> [port] [username]

The bot uses offline-mode authentication by default. It documents the smallest useful shape of a
mcflayer program: create a Bot, register handlers with ``@bot.event``, ``connect()``, then
``run()``.
"""

from __future__ import annotations

import asyncio
import contextlib
import sys

from pyflayer import Bot
from pyflayer.events import ChatEvent, SpawnEvent


async def main(host: str, port: int, username: str) -> None:
    bot = Bot(username, host=host, port=port, version="1.8.9")

    @bot.event
    async def on_spawn(event: SpawnEvent) -> None:
        print(f"spawned at {event.position} (yaw={event.yaw:.1f})")

    @bot.event
    async def on_chat(event: ChatEvent) -> None:
        message = event.message
        sender = message.sender or "server"
        print(f"<{sender}> {message.content}")

    try:
        await bot.connect()
        await bot.run()
    finally:
        await bot.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "play.example.net"
    target_port = int(sys.argv[2]) if len(sys.argv) > 2 else 25565
    name = sys.argv[3] if len(sys.argv) > 3 else "Steve"
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(main(target, target_port, name))
