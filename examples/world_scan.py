"""Scan loaded chunks for blocks around the spawn point.

Usage:
    python examples/world_scan.py <host> [port] [username] [block_name]

Requires the server to be in offline mode unless you also supply an authentication provider.
Run it while the bot is connected: chunks arrive after spawn.
"""

from __future__ import annotations

import asyncio
import sys

from pyflayer import Bot
from pyflayer.events import SpawnEvent


async def main(host: str, port: int, username: str, block: str) -> None:
    bot = Bot(username, host=host, port=port, version="1.8.9")

    @bot.event
    async def on_spawn(event: SpawnEvent) -> None:
        # Give the server a moment to stream the nearby chunks.
        await asyncio.sleep(2)
        hits = bot.find_blocks(block, within=32.0, count=5)
        print(f"nearest {block!r} blocks: {[pos.to_tuple() for pos in hits]}")
        if bot.position is not None:
            here = bot.position.floored()
            state = bot.world.block_at(here.offset(0, -1, 0))
            print(f"standing on {state.name!r} (state id {state.state_id})")

    try:
        await bot.connect()
        await bot.wait_for(SpawnEvent, timeout=30)
        await asyncio.sleep(5)
    finally:
        await bot.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "play.example.net"
    target_port = int(sys.argv[2]) if len(sys.argv) > 2 else 25565
    name = sys.argv[3] if len(sys.argv) > 3 else "Steve"
    target_block = sys.argv[4] if len(sys.argv) > 4 else "stone"
    asyncio.run(main(target, target_port, name, target_block))
