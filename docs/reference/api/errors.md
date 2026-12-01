---
description: API reference for every mcflayer exception, its class hierarchy and its extra fields.
---

# Errors API

## What you'll learn

- The full exception tree and where each class lives.
- The fields carried by each exception.
- Which exceptions mean "bug", "environment" or "expected control flow".

## Reading an exception

Every library exception derives from `PyFlayerError`. It stores a `message` and a `fields` mapping,
and `str(exc)` appends the fields:

```python
from pyflayer.errors import PyFlayerError

try:
    ...
except PyFlayerError as exc:
    print(exc.message)
    print(exc.fields)          # e.g. {"packet": "chat_message", "offset": 12}
```

## The tree

```mermaid
flowchart TB
    Base[PyFlayerError]
    Base --> Protocol[ProtocolError]
    Protocol --> Malformed[MalformedPacket]
    Protocol --> Unknown[UnknownPacket]
    Protocol --> Framing[FramingError]
    Protocol --> Compression[CompressionError]
    Protocol --> State[StateError]
    Protocol --> Version[UnsupportedVersion]
    Protocol --> Type[UnsupportedType]
    Base --> Feature[UnsupportedFeatureError]
    Base --> Closed[ConnectionClosed]
    Base --> Auth[AuthError]
    Base --> Login[LoginRejected]
    Base --> Kick[KickedError]
    Base --> Data[DataError]
    Data --> Missing[MissingRegistryEntry]
    Base --> World[WorldError]
    World --> Chunk[ChunkNotLoaded]
    World --> Bounds[OutOfWorldBounds]
    Base --> Action[ActionError]
    Action --> Busy[ActionBusy]
    Action --> Preempted[ActionPreempted]
    Action --> Cancelled[ActionCancelled]
    Action --> Failed[ActionFailed]
    Action --> Revoked[LeaseRevoked]
    Base --> Path[PathError]
    Path --> NoPath[NoPath]
    Path --> Timeout[PathTimeout]
    Base --> Ext[ExtensionError]
    Ext --> NotLoaded[ExtensionNotLoaded]
    Ext --> Already[ExtensionAlreadyLoaded]
    Ext --> ExtFailed[ExtensionFailed]
```

## Protocol

| Exception | Extra fields | Raised when |
|---|---|---|
| `ProtocolError` | — | Base for framing/codec/state errors. |
| `MalformedPacket` | `offset`, `packet` | Bytes did not match the wire format. |
| `UnknownPacket` | `packet_id`, `raw` | A packet id has no registered codec; retained so callers can skip it. |
| `FramingError` | — | Length prefix or frame body is invalid. |
| `CompressionError` | — | Compressed frame could not be inflated or cleared. |
| `StateError` | `current`, `target` | Illegal connection-state transition. |
| `UnsupportedVersion` | `version` | No bundled data for the requested version. |
| `UnsupportedFeatureError` | `feature`, `version`, `tier` | A feature is not implemented for the connected version. |
| `UnsupportedType` | `type_name` | A protocol type cannot be compiled for this version. |

## Connection, auth and login

| Exception | Extra fields | Raised when |
|---|---|---|
| `ConnectionClosed` | `bytes_consumed`, `expected` | The socket closed unexpectedly or a send was attempted offline. |
| `AuthError` | — | Authentication failed or a username is invalid. |
| `LoginRejected` | `reason` | The server refused the login. |
| `KickedError` | `reason` (a `ChatComponent`) | The server kicked the bot during play. |

## Data and world

| Exception | Extra fields | Raised when |
|---|---|---|
| `DataError` | — | Data files are missing or malformed. |
| `MissingRegistryEntry` | `registry`, `key` | A registry lookup found nothing. |
| `WorldError` | — | Base for world query errors. |
| `ChunkNotLoaded` | `pos` | A strict block read touched an unloaded chunk. |
| `OutOfWorldBounds` | — | A read fell outside the vertical world bounds. |

## Actions and pathfinding

| Exception | Extra fields | Raised when |
|---|---|---|
| `ActionError` | — | Base for scheduler errors. |
| `ActionBusy` | — | Resources are held and the submit refused to preempt. |
| `ActionPreempted` | — | A higher-priority action took the lease. |
| `ActionCancelled` | — | The handle was cancelled. |
| `ActionFailed` | — | `run()` raised. |
| `LeaseRevoked` | — | A revoked lease was used. |
| `PathError` | — | Base for planner errors. |
| `NoPath` | `partial` | No complete path was found and `allow_partial=False`. |
| `PathTimeout` | — | The search budget was exhausted. |

## Extensions

| Exception | Raised when |
|---|---|
| `ExtensionError` | Base for extension errors. |
| `ExtensionNotLoaded` | Unloading or reloading a module that is not loaded. |
| `ExtensionAlreadyLoaded` | Loading a module twice. |
| `ExtensionFailed` | `setup`/`teardown` raised; registrations were rolled back. |

## Catch strategy

```python
from pyflayer.errors import (
    ActionPreempted,
    KickedError,
    NoPath,
    PyFlayerError,
)

try:
    await bot.actions.goto(target)
except ActionPreempted:
    pass                      # expected: something more important ran
except NoPath:
    pass                      # expected: unreachable with current chunks
except KickedError as exc:
    print("kicked:", exc.reason.plain_text())
except PyFlayerError:
    raise                     # unexpected library failure: surface it
```

Always let `asyncio.CancelledError` propagate; it is not a `PyFlayerError` and must not be swallowed.

## Exhaustive reference

::: pyflayer.errors

## Next steps

- [Concepts: errors, reconnect and logging](../../concepts/errors.md)
- [FAQ / Troubleshooting](../../faq.md)
- [Protocol and auth API](protocol.md)
