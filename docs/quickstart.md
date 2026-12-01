---
description: Connect your first Minecraft 1.8.9 bot, receive events, chat, and disconnect cleanly.
---

# Quickstart

## What you'll learn

- The three calls every bot makes: `connect()`, event handlers, `run()`.
- How to wait for spawn before trusting the bot's position.
- How to send chat and a server command.
- How to shut down without leaking a socket or a background task.

This page assumes you have installed mcflayer ([Installation](installation.md)) and that you are
pointing at a **Minecraft Java 1.8.9** server. For local testing, an offline-mode server is
easiest.

## The smallest useful bot

A bot joins a server, prints chat, and stays connected until you stop it. Save this as
`chat_bot.py` (the same file lives at `examples/chat_bot.py` in the repository).

```python
import asyncio

from pyflayer import Bot
from pyflayer.events import ChatEvent, SpawnEvent


async def main() -> None:
    bot = Bot("Steve", host="127.0.0.1", port=25565, version="1.8.9")

    @bot.event
    async def on_spawn(event: SpawnEvent) -> None:
        print("spawned at", event.position)

    @bot.event
    async def on_chat(event: ChatEvent) -> None:
        message = event.message
        print(f"<{message.sender or 'server'}> {message.content}")

    await bot.connect()   # completes after Join Game
    await bot.run()       # reads packets until the connection ends


asyncio.run(main())
```

Run it:

```bash
python chat_bot.py
```

### What happens, in order

1. `Bot(...)` loads 1.8.9 data and creates an empty world, inventory, event bus and scheduler.
2. `connect()` opens the socket, performs the login handshake, and returns the `JoinEvent`.
3. Chunks and a position packet arrive. The position packet produces `SpawnEvent`, which sets
   `bot.position` and starts the physics loop.
4. `run()` keeps reading packets and dispatching events until the server closes the connection or
   you call `close()`.

!!! warning "Join is not spawn"
    `connect()` returns when **Join Game** arrives. The player is not spawned and `bot.position`
    may still be `None`. Wait for `SpawnEvent` (or `await bot.wait_for(SpawnEvent)`) before reading
    position, finding blocks, or walking.

## Wait for spawn explicitly

If you want a short script rather than a long-running bot, wait for the event instead of calling
`run()` forever:

```python
import asyncio

from pyflayer import Bot
from pyflayer.events import SpawnEvent


async def main() -> None:
    bot = Bot("Steve", host="127.0.0.1", version="1.8.9")
    try:
        await bot.connect()
        spawn = await bot.wait_for(SpawnEvent, timeout=30)
        print("I am at", spawn.position)
    finally:
        await bot.close()


asyncio.run(main())
```

`wait_for` raises `TimeoutError` if the event does not arrive in time. `finally` guarantees the
socket is closed even when an exception escapes.

## Send chat and commands

```python
await bot.chat("hello everyone")          # public chat, rate limited, split at 256 chars
await bot.send_command("help")            # sends "/help"
await bot.send_command("/gamemode creative")
```

`chat()` and `send_command()` are separate on purpose. `send_command()` adds the leading slash for
you and never splits the text. Both share the same outbound rate limiter, so a burst of messages is
spaced out instead of kicked for spam.

## Handle events three ways

=== "Decorator"

    ```python
    @bot.event
    async def on_chat(event: ChatEvent) -> None:
        print(event.message.content)
    ```

=== "Explicit subscribe"

    ```python
    async def handler(event: ChatEvent) -> None:
        print(event.message.content)

    bot.events.subscribe(ChatEvent, handler)
    ```

=== "Await one occurrence"

    ```python
    event = await bot.wait_for(ChatEvent, check=lambda e: "hi" in e.message.content)
    ```

The decorator derives the event type from the function name: `on_chat` means `ChatEvent`. An
unknown name raises `ValueError` immediately at registration time, which catches typos early.

## Ping before you join

If you only need server information, use Server List Ping. No account is required.

```python
import asyncio
from pyflayer import ping

status = asyncio.run(ping("play.example.net", protocol="1.8.9"))
print(status.motd(), status.online_players, "/", status.max_players)
```

Command-line equivalent:

```bash
python -m pyflayer.protocol.status play.example.net
```

## Use the built-in CLI

The package ships a small client that joins a server, optionally sends chat, and prints incoming
chat:

```bash
python -m pyflayer.cli play.example.net --username Steve --timeout 15 --chat hello
```

`--timeout` is how many seconds to stay connected **after joining**, not a connect timeout.

## A complete offline test with the fake server

You do not need a real server to test your handler logic. `pyflayer.testing.FakeServer` is an
in-process offline-mode server used by the library's own tests:

```python
import asyncio

from pyflayer import Bot
from pyflayer.events import ChatEvent
from pyflayer.testing import FakeServer


async def main() -> None:
    async with FakeServer() as server:
        bot = Bot("Steve", host="127.0.0.1", port=server.port, use_srv=False)
        seen: list[str] = []

        @bot.event
        async def on_chat(event: ChatEvent) -> None:
            seen.append(event.message.content)

        await bot.connect()
        server.announce("hello")
        await asyncio.sleep(0.2)
        print(seen)
        await bot.close()


asyncio.run(main())
```

## Common mistakes

| Mistake | What happens | Fix |
|---|---|---|
| Reading `bot.position` right after `connect()` | It may be `None`. | Wait for `SpawnEvent`. |
| Calling `bot.run()` without `connect()` | `AssertionError`. | `await bot.connect()` first. |
| Forgetting `await` on `connect()`/`chat()` | Coroutine never runs; warning at GC. | Always `await` coroutine methods. |
| Using `version="1.20"` | Data may load, but the protocol is unverified. | Use `1.8.9`. |
| Blocking the event loop with `time.sleep` | Physics stalls, keep-alives are late. | Use `asyncio.sleep`. |
| Expecting commands to need `command_prefix=` | `CommandPrefixError`. | Use `prefix=`; see [Commands](concepts/commands.md). |

## Next steps

- [asyncio and the event loop](concepts/asyncio.md) — why blocking calls break bots.
- [Connections and lifecycle](concepts/connection.md) — reconnect, timeouts and clean shutdown.
- [Events](concepts/events.md) — waiters, streams, priorities and listener errors.
- [Cookbook](cookbook.md) — recipes for chat, mining, walking and commands.
