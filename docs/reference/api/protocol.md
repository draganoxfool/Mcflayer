---
description: API reference for the protocol client, connections, framing, buffers, registries, auth, status and wire types.
---

# Protocol and auth API

## What you'll learn

- The low-level connection and framing surfaces.
- Packet registry, codec and state machine types.
- Authentication providers and Server List Ping.
- Wire primitives for NBT, positions, slots and UUIDs.

Most bots never touch this layer directly. Use it for tools, tests and protocol debugging.

## `ProtocolClient`

```python
ProtocolClient(
    host,
    username=None,
    *,
    port=25565,
    version="1.8.9",
    auth=None,
    use_srv=True,
    clock=None,
    connect_timeout=10.0,
    read_timeout=None,
    use_compression=True,
)
```

**Raises:** `ValueError` when neither `auth` nor `username` is given.

| Member | Summary |
|---|---|
| `protocol` | Advertised protocol number. |
| `connected` | TCP connection open and not closed. |
| `await connect(*, host=None, port=None)` | Full handshake; returns `Session`. |
| `await close()` | Idempotent close. |
| `await send_packet(name, fields=None)` | Encode and send a Play packet. |
| `await send_chat(message)` | 1.8 unsigned chat or command. |
| `packets()` | Async iterator of decoded Play packets. |
| `await read_packet()` | Exactly one Play packet. |
| `set_compression(threshold)` | Apply a compression threshold. |
| `packet_id(state, direction, name)` | Debugging aid. |

Also exposes `registry`, `state` (`StateMachine`), `session`, `mc`, `encrypted`,
`compression_threshold`, `skipped_packets`, `unknown_packet_ids`.

## Connection and framing

`Connection.open(host, port=25565, *, use_srv=True, connect_timeout=10.0, read_timeout=None,
clock=None)` resolves SRV and connects. Instance members: `codec`, `encrypted`,
`enable_encryption(shared_secret)`, `set_compression(threshold)`, `await read_payload()`,
`await write_payload(payload)`, `await close()`.

`FrameCodec`: `compression_enabled`, `encode(payload)`, `decode(body)`. Constants `MAX_FRAME`,
`MAX_UNCOMPRESSED`. Helpers: `read_frame_async`, `write_frame_async`, `decode_packet_id`,
`peek_packet_size`, `frame_reader`.

`ResolvedAddress` fields: `host`, `port`, `srv`. `resolve_address(host, port=25565, *,
timeout=3.0)` performs SRV resolution.

## Buffers

`PacketReader` is a bounds-checked reader over bytes: primitives (`read_u8` … `read_f64`,
`read_bool`, `read_varint`, `read_varlong`), `read_string`, `read_uuid`, `read_position`,
`read_nbt`, `read_slot`, `read_bitset`, `read_optional`, `read_array`, plus `offset`, `remaining`,
`tell`, `skip`, `unread_bytes`, `ensure_finished`.

`PacketWriter` mirrors them (`write_*`, `to_bytes`), including `write_string`, `write_position`,
`write_nbt`, `write_slot`, `write_bitset`.

```python
from pyflayer.protocol import PacketReader, PacketWriter

w = PacketWriter()
w.write_varint(300)
w.write_string("hi")
r = PacketReader(w.to_bytes())
assert (r.read_varint(), r.read_string()) == (300, "hi")
```

## Packets, registry and state

| Type | Summary |
|---|---|
| `Packet` | `name`, `fields`, `state`, `direction`, `raw_len`. |
| `PacketCodec` | `build(mc, compiler, state, direction)`, `decode(payload)`, `encode(name, fields)`. |
| `PacketRegistry` | `codec`, `decode`, `encode`, `packet_names`, `packet_id`, `packet_name`, `compile_all`, `register_native`. |
| `StateMachine` | `state`, `history`, `closed`, `can(target)`, `transition(target)`, `close()`. |
| `ProtocolCompiler` | `compile_type`, `packet_codec`, `compile_state`. |
| `CompileReport` | `state`, `direction`, `compiled`, `unsupported`, `ok`. |

`ConnectionState` is a `StrEnum` shared with the models layer. `LEGAL_TRANSITIONS` documents allowed
state changes.

## VarInts and crypto

`encode_varint`, `decode_varint`, `encode_varlong`, `decode_varlong`, async `read_varint`,
`read_varlong`, and sync variants for tools. `CipherPair` provides `encrypt`/`decrypt` (AES-128-CFB8);
`encrypt_rsa(public_key_der, data)` implements PKCS#1 v1.5.

## Wire types

| Module | Symbols |
|---|---|
| `protocol.types.nbt` | `read_nbt`, `write_nbt`, named/unnamed forms, `NBTNamed`, `NBTList`, tag constants |
| `protocol.types.position` | `pack_position`, `unpack_position`, `packed_range_ok` |
| `protocol.types.slot` | `read_slot`, `write_slot` |
| `protocol.types.uuid` | `read_uuid`, `write_uuid`, `uuid_from_int`, `uuid_to_int`, `parse_uuid` |
| `protocol.types.bitset` | `read_bitset`, `write_bitset` |
| `protocol.native` | `decode_legacy_chunk`, `LegacyChunkData`, `EntityMetadataLoopCodec` |

## Authentication

| Provider | Constructor | Notes |
|---|---|---|
| `OfflineAuth` | `(username)` | Derives an offline UUID; `join` is a no-op. |
| `MicrosoftAuth` | `(*, client_id, on_device_code=None, refresh_token=None, clock=None, timeout=20.0, client=None)` | Device-code flow. |
| `StaticAuth` | `(session)` or a prebuilt `Session` | Returns a fixed session. |

`Session` fields: `username`, `uuid`, `access_token`, `xuid`; properties `online`,
`uuid_no_dashes`.

Helpers: `validate_username`, `offline_uuid`, `server_hash(server_id, shared_secret,
public_key)`, `await join_session(session, digest, *, client=None, timeout=15.0)`.

```python
from pyflayer.protocol.auth.offline import OfflineAuth

auth = OfflineAuth("Steve")
session = await auth.login()
print(session.username, session.uuid)
```

## Server List Ping

`await ping(host, port=25565, *, protocol="1.8.9", use_srv=True, timeout=5.0, clock=None)`
returns `ServerStatus`.

`ServerStatus` fields: `version_name`, `protocol`, `max_players`, `online_players`, `description`,
`sample`, `favicon`, `latency_ms`, `raw`; properties `motd()`, `favicon_png()`. `StatusPlayer`
fields: `name`, `uuid`. `parse_status_json(payload, *, latency_ms=0.0)` parses a response.

```python
from pyflayer import ping

status = await ping("play.example.net")
print(status.motd(), status.online_players)
```

## Exhaustive reference

::: pyflayer.protocol.client

::: pyflayer.protocol.connection

::: pyflayer.protocol.framing

::: pyflayer.protocol.buffer

::: pyflayer.protocol.registry

::: pyflayer.protocol.state

::: pyflayer.protocol.protodef

::: pyflayer.protocol.varint

::: pyflayer.protocol.crypto

::: pyflayer.protocol.auth.offline

::: pyflayer.protocol.auth.microsoft

::: pyflayer.protocol.auth.base

::: pyflayer.protocol.auth.session_join

::: pyflayer.protocol.types.nbt

::: pyflayer.protocol.types.position

::: pyflayer.protocol.types.uuid

::: pyflayer.protocol.types.bitset

::: pyflayer.protocol.types.slot

::: pyflayer.protocol.status

## Next steps

- [Data and versions API](data.md)
- [Errors API](errors.md)
- [Architecture](../../architecture.md)
