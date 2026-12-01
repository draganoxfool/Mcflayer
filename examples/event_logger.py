"""Print every lifecycle event a bot receives, then disconnect after spawning.

Usage:
    python examples/event_logger.py <host> [port] [username]
"""

from __future__ import annotations

import asyncio
import sys

from pyflayer import Bot
from pyflayer.events import (
    ConnectEvent,
    DeathEvent,
    DisconnectEvent,
    HealthEvent,
    JoinEvent,
    KickEvent,
    LoginEvent,
    SpawnEvent,
)


async def main(host: str, port: int, username: str) -> None:
    bot = Bot(username, host=host, port=port, version="1.8.9")

    @bot.event
    async def on_connect(event: ConnectEvent) -> None:
        print(f"connecting to {event.host}:{event.port} (protocol {event.protocol})")

    @bot.event
    async def on_login(event: LoginEvent) -> None:
        print(f"logged in as {event.username} ({event.uuid})")

    @bot.event
    async def on_join(event: JoinEvent) -> None:
        print(f"joined: entity={event.entity_id} mode={event.game_mode} dim={event.dimension}")

    @bot.event
    async def on_spawn(event: SpawnEvent) -> None:
        print(f"spawned at {event.position}")
        await bot.chat("hello from mcflayer")

    @bot.event
    async def on_health(event: HealthEvent) -> None:
        print(f"health={event.health:.1f} food={event.food} saturation={event.saturation:.1f}")

    @bot.event
    async def on_death(event: DeathEvent) -> None:
        print(f"died with health={event.health}")

    @bot.event
    async def on_kick(event: KickEvent) -> None:
        print(f"kicked: {event.reason_text}")

    @bot.event
    async def on_disconnect(event: DisconnectEvent) -> None:
        print(f"disconnected: {event.reason}")

    try:
        await bot.connect()
        await bot.wait_for(SpawnEvent, timeout=30)
        await asyncio.sleep(2)
    finally:
        await bot.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "play.example.net"
    target_port = int(sys.argv[2]) if len(sys.argv) > 2 else 25565
    name = sys.argv[3] if len(sys.argv) > 3 else "Steve"
    asyncio.run(main(target, target_port, name))
