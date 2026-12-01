---
description: API reference for the FakeServer test harness and the pyflayer-connect command-line client.
---

# Testing and CLI API

## What you'll learn

- How to run an in-process server for deterministic tests.
- Which hooks `FakeServer` exposes to script a scenario.
- How to use the `pyflayer-connect` CLI as a smoke test.

## `FakeServer`

`pyflayer.testing.FakeServer` is a scriptable offline-mode server. It performs the real handshake,
optional encryption and compression, then Join Game and spawn. Use it to test handlers without a
Minecraft server.

```python
FakeServer(
    *,
    version="1.8.9",
    compression=-1,
    encryption=False,
    kick_after_join=False,
    kick_reason='{"text":"test kick"}',
    reject_login=None,
    join_delay=0.0,
    host="127.0.0.1",
    port=0,
)
```

| Parameter | Type | Default | Description |
|---|---|---|---|
| `version` | `str` | `"1.8.9"` | Served version; data must be vendored. |
| `compression` | `int` | `-1` | Set Compression threshold, or `-1` to leave it off. |
| `encryption` | `bool` | `False` | Require the RSA/AES handshake. |
| `kick_after_join` | `bool` | `False` | Kick immediately after Join Game. |
| `kick_reason` | `str` | `'{"text":"test kick"}'` | Kick reason component. |
| `reject_login` | `str \| None` | `None` | Reject login with this reason component. |
| `join_delay` | `float` | `0.0` | Delay before Join Game. |
| `host` | `str` | `"127.0.0.1"` | Bind address. |
| `port` | `int` | `0` | Bind port; `0` picks a free one. |

### Methods

| Member | Summary |
|---|---|
| `await start()` | Bind and listen; returns `self`. |
| `await stop()` | Close the listener and every connection. |
| `async with FakeServer() as server` | Start on entry, stop on exit. |
| `send_play(name, fields=None)` | Send a Play packet to every live connection. |
| `announce(text)` | Send a server chat line. |
| `encode(state, direction, name, fields)` | Encode with the server registry. |
| `decode(state, direction, payload)` | Decode with the server registry. |

### Recorded state

| Attribute | Contents |
|---|---|
| `port` | The bound port (after `start()`). |
| `received` | Decoded client packets. |
| `chats` | Chat text the client sent. |
| `usernames` | Usernames seen at login. |
| `settings` | Last client-settings packet. |
| `keep_alives` | Keep-alive ids received. |

### Example

```python
import asyncio
from pyflayer import Bot
from pyflayer.events import ChatEvent, SpawnEvent
from pyflayer.testing import FakeServer

async def main() -> None:
    async with FakeServer(compression=256) as server:
        bot = Bot("Steve", host="127.0.0.1", port=server.port, use_srv=False)
        seen: list[str] = []

        @bot.event
        async def on_chat(event: ChatEvent) -> None:
            seen.append(event.message.content)

        await bot.connect()
        await bot.wait_for(SpawnEvent, timeout=10)
        server.announce("hello")
        await asyncio.sleep(0.2)
        assert seen == ["hello"], seen
        await bot.close()

asyncio.run(main())
```

**Raises:** nothing of its own; connection helpers raise the same errors as the client.

**Notes:** `FakeServer` binds to `127.0.0.1`; always pass `use_srv=False` to the bot so it does not
resolve an SRV record. `port` is only valid after `start()` (or inside the context manager).

## `FakeClock`

`pyflayer._internal.clock.FakeClock` is an injectable time source for deterministic timeouts,
rate limits and tick loops. It is internal but stable enough for tests.

| Member | Summary |
|---|---|
| `now()` | Current monotonic seconds. |
| `advance(seconds)` | Move time forward, waking sleepers. |
| `await advance_async(seconds)` | Advance and let awakened tasks run. |
| `await sleep(seconds)` | Register a sleeper and yield. |

```python
from pyflayer._internal.clock import FakeClock

clock = FakeClock()
bot = Bot("Steve", host="127.0.0.1", clock=clock)
# Deterministic timeouts now follow clock.advance().
```

## CLI: version data

`python -m pyflayer data` lists and fetches the versions pinned in `data/versions.lock`.
Each download is checked against its recorded size and SHA-256.

```bash
python -m pyflayer data list
python -m pyflayer data fetch 1.20.4
python -m pyflayer data fetch --all
pyflayer-data list
```

Use `--cache-dir` or `PYFLAYER_CACHE_DIR` to change the cache, and set
`PYFLAYER_DATA_DIR` to the printed path before loading the fetched version. Exit codes are
`0` success, `1` data/download error and `2` invalid arguments. See
[Packaging and version data](../../versions/packaging.md).

## CLI: `pyflayer-connect`

Joins a server, prints chat, optionally sends one message, and exits after a timeout.

```bash
pyflayer-connect play.example.net --username Steve --timeout 30
pyflayer-connect 127.0.0.1 --username Steve --chat "/help" --no-srv -v
python -m pyflayer.cli 127.0.0.1 --username Steve --timeout 5
```

| Flag | Default | Description |
|---|---|---|
| `host` | required | Hostname or IP. |
| `--username`, `-u` | required | Offline-mode username. |
| `--port` | `25565` | Server port. |
| `--version` | `"1.8.9"` | Minecraft version. |
| `--timeout` | `30.0` | Seconds to stay connected. |
| `--chat` | — | Message or `/command` to send after joining. |
| `--no-srv` | off | Skip SRV resolution. |
| `--reconnect` | off | Retry the packet loop with backoff. |
| `--verbose`, `-v` | off | Debug logging. |

Exit codes: `0` success, `1` connection failure, `130` interrupt.

```python
from pyflayer.cli import main

raise SystemExit(main(["127.0.0.1", "--username", "Steve", "--timeout", "2"]))
```

**Notes:** The CLI uses `configure()` for logging. It sends `--chat` verbatim: a leading `/` becomes a
server command, anything else becomes public chat.

## Exhaustive reference

::: pyflayer.testing.fake_server

::: pyflayer.cli

## Next steps

- [Cookbook: test without a server](../../cookbook.md#test-without-a-server)
- [Concepts: asyncio and the event loop](../../concepts/asyncio.md)
- [Bot API](bot.md)
