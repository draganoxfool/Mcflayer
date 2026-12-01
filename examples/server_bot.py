"""A server-ready bot: anti-AFK jiggles plus regex chat automation.

Usage:
    python examples/server_bot.py <host> [port] [username]

What it demonstrates:

* ``AntiAFK`` keeps the session alive on servers that kick idle players.
* ``ChatAutomation`` answers plugin messages (welcome, captcha prompts, whispers).
* Every helper cooperates with the action scheduler instead of writing packets directly.
"""

from __future__ import annotations

import asyncio
import sys

from pyflayer import Bot
from pyflayer.automation import AntiAFK, ChatAutomation
from pyflayer.events import ChatEvent, SpawnEvent


async def main(host: str, port: int, username: str) -> None:
    bot = Bot(username, host=host, port=port, version="1.8.9")
    chat = ChatAutomation(bot)
    afk = AntiAFK(bot, interval=40.0, actions=("look", "jump"))

    @chat.on(r"welcome,? (?P<name>\w+)")
    async def welcome(event: ChatEvent, match) -> None:
        await bot.chat(f"hi {match['name']}")

    @chat.on(r"you are in queue|position \d+", cooldown=10.0)
    async def queue(event: ChatEvent, match) -> None:
        print(f"queue notice: {event.message.content}")

    @bot.event
    async def on_spawn(event: SpawnEvent) -> None:
        print(f"spawned at {event.position}")
        await bot.chat("hello from mcflayer")

    chat.start()
    afk.start()
    try:
        await bot.connect()
        await bot.run()
    finally:
        await afk.stop()
        chat.stop()
        await bot.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "play.example.net"
    target_port = int(sys.argv[2]) if len(sys.argv) > 2 else 25565
    name = sys.argv[3] if len(sys.argv) > 3 else "mcflayer"
    asyncio.run(main(target, target_port, name))
