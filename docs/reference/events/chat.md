---
description: Chat, tab-list player info, and inventory change events with payload tables.
---

# Chat and players

## What you'll learn

- How a raw chat packet becomes a `ChatMessage`.
- What tab-list updates look like and which actions exist.
- How inventory events encode window slot changes.

---

## `ChatEvent` → `on_chat`

**Fires when:** a chat packet arrives, including public chat, system messages and action-bar text.

| Field | Type | Description |
|---|---|---|
| `message` | `ChatMessage` | Parsed line. |

`ChatMessage` fields:

| Field | Type | Description |
|---|---|---|
| `content` | `str` | Plain text body (formatting codes preserved). |
| `sender` | `str \| None` | Best-effort sender, or `None` for server messages. |
| `position` | `str` | `"chat"`, `"system"` or `"action_bar"`. |
| `is_whisper` | `bool` | Heuristic: the line looks like a private message. |
| `component` | `ChatComponent` | Parsed component tree. |
| `raw` | `dict[str, object]` | Original JSON mapping for plugin-specific parsing. |

```python tab="Decorator"
@bot.event
async def on_chat(event: ChatEvent) -> None:
    msg = event.message
    print(f"[{msg.position}] {msg.sender or 'server'}: {msg.content}")
```

```python tab="Waiter"
event = await bot.wait_for(
    ChatEvent,
    check=lambda e: e.message.sender == "Admin",
    timeout=300,
)
```

**Notes:** The parser unwraps `chat.type.text` and similar translation keys to recover sender/body.
Plugin-formatted lines may produce `sender=None`; inspect `raw` when the default parse is wrong.
`is_whisper` is a heuristic, not a protocol flag.

---

## `PlayerInfoEvent` → `on_player_info`

**Fires when:** a player-info packet entry is added, updated or removed. One event per entry.

| Field | Type | Description |
|---|---|---|
| `action` | `str` | `add_player`, `update_game_mode`, `update_latency`, `update_display_name`, `remove_player`. |
| `uuid` | `str` | Player UUID. |
| `name` | `str \| None` | Tab-list name. |
| `ping` | `int \| None` | Latency in milliseconds. |
| `game_mode` | `int \| None` | Game mode id. |
| `display_name` | `str \| None` | Flattened display name. |

```python tab="Decorator"
@bot.event
async def on_player_info(event: PlayerInfoEvent) -> None:
    print(event.action, event.name, event.ping)
```

```python tab="Waiter"
event = await bot.wait_for(
    PlayerInfoEvent,
    check=lambda e: e.name == "Alex" and e.action == "add_player",
    timeout=60,
)
```

**Notes:** Only `add_player` creates an entry in `bot.players`; updates for unknown players are
ignored (proxies commonly send them). On `remove_player`, `name` is the name from the removed entry
when it was known. `bot.players` is keyed by UUID.

---

## `InventoryChangedEvent` → `on_inventory_changed`

**Fires when:** window contents are replaced, one slot changes, or the held hotbar slot changes.

| Field | Type | Description |
|---|---|---|
| `window_id` | `int` | Window that changed (0 is the player inventory). |
| `slot` | `int` | Slot index; `-1` means the whole window changed; `-2` means the cursor stack. |
| `item` | `object` | New `ItemStack`, or `None` for a full-window refresh. |

```python tab="Decorator"
@bot.event
async def on_inventory_changed(event: InventoryChangedEvent) -> None:
    print(event.window_id, event.slot, event.item)
```

```python tab="Waiter"
event = await bot.wait_for(InventoryChangedEvent, timeout=30)
```

**Notes:** `slot=-1` is a bulk refresh (`window_items`); `slot=-2` is the 1.8 cursor slot (the item
held by the mouse). A held-hotbar change reports `36 + held_slot`. Closing a window does not emit
this event, but the bot clears the cursor locally.

## Next steps

- [World and entities](world.md)
- [Lifecycle and session](lifecycle.md)
- [Commands](../../concepts/commands.md) — how `ChatEvent` becomes a command.
