"""Mine a handful of resource blocks, then report what happened.

Usage:
    python examples/gather_demo.py <host> [port] [username]

Requires a server where the bot spawns in survival or creative mode and the target ores are
reachable. ``Gatherer`` uses ``bot.find_blocks`` and the action scheduler, so it stops cleanly on
disconnect, death or when no more targets are visible.
"""

from __future__ import annotations

import asyncio
import sys

from pyflayer import Bot
from pyflayer.automation import Gatherer
from pyflayer.events import SpawnEvent


async def main(host: str, port: int, username: str) -> None:
    bot = Bot(username, host=host, port=port, version="1.8.9")
    await bot.connect()
    try:
        await bot.wait_for(SpawnEvent, timeout=30.0)
        miner = Gatherer(
            bot,
            targets=("coal_ore", "iron_ore"),
            radius=24.0,
            max_blocks=16,
        )
        result = await miner.run()
        print(f"mined={result.count} stopped={result.stopped} skipped={len(result.skipped)}")
        for pos in result.mined:
            print(f"  {pos.x},{pos.y},{pos.z}")
    finally:
        await bot.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
    target_port = int(sys.argv[2]) if len(sys.argv) > 2 else 25565
    name = sys.argv[3] if len(sys.argv) > 3 else "mcflayer"
    asyncio.run(main(target, target_port, name))
