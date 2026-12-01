"""Walk to a coordinate with the action scheduler and A* pathfinder.

Usage:
    python examples/goto_example.py <host> [port] [username]

The target is 10 blocks along +X from the spawn position. The example waits for spawn, then submits
a ``GoTo`` action and awaits its handle. It is intentionally short; production bots should handle
``NoPath`` and ``ActionPreempted``.
"""

from __future__ import annotations

import asyncio
import sys

from pyflayer import Bot
from pyflayer.errors import NoPath
from pyflayer.events import SpawnEvent


async def main(host: str, port: int, username: str) -> None:
    bot = Bot(username, host=host, port=port, version="1.8.9", join_timeout=30.0)

    try:
        await bot.connect()
        spawn = await bot.wait_for(SpawnEvent, timeout=30)
        target = spawn.position.floored().offset(10, 0, 0)
        print(f"walking from {spawn.position.floored()} to {target}")

        handle = bot.actions.goto(target)
        try:
            path = await asyncio.wait_for(handle, timeout=60)
        except NoPath:
            print("no path found")
        except asyncio.TimeoutError:
            print("path did not finish within 60 s")
            handle.cancel("example timeout")
        else:
            print(f"arrived; path used {len(path.points)} waypoints")
    finally:
        await bot.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "play.example.net"
    target_port = int(sys.argv[2]) if len(sys.argv) > 2 else 25565
    name = sys.argv[3] if len(sys.argv) > 3 else "Steve"
    asyncio.run(main(target, target_port, name))
