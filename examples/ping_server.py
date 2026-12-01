"""Ping a server with Server List Ping and print its status.

Usage:
    python examples/ping_server.py <host> [port]

This does not log in, so it works for online-mode servers without credentials.
"""

from __future__ import annotations

import asyncio
import sys

from pyflayer import ping


async def main(host: str, port: int) -> None:
    status = await ping(host, port, protocol="1.8.9", timeout=5.0)
    print(f"{host}:{port}")
    print(f"  version:  {status.version_name} (protocol {status.protocol})")
    print(f"  players:  {status.online_players}/{status.max_players}")
    print(f"  latency:  {status.latency_ms:.0f} ms")
    print(f"  motd:     {status.motd()}")


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "play.example.net"
    target_port = int(sys.argv[2]) if len(sys.argv) > 2 else 25565
    asyncio.run(main(target, target_port))
