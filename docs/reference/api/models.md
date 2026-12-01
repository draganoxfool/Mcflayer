---
description: API reference for value types, vectors, positions, enums, item stacks and chat components.
---

# Models API

## What you'll learn

- The coordinate and geometry types and their helpers.
- The protocol enums and their wire meanings.
- Item stacks and chat component parsing.

## Coordinates

| Type | Fields | Notable members |
|---|---|---|
| `Vec3` | `x`, `y`, `z` (float) | `dot`, `cross`, `length`, `length_squared`, `normalize`, `distance_to`, `floored`, `to_tuple` |
| `BlockPos` | `x`, `y`, `z` (int) | `offset`, `with_y`, `chunk`, `section`, `local_x`, `local_z`, `local_y`, `to_tuple`, `to_vec3` |
| `ChunkPos` | `x`, `z` | `to_block(y=0)`, `to_tuple` |
| `SectionPos` | `x`, `y`, `z` | `to_tuple`, `from_block(pos)` |

```python
from pyflayer.models import BlockPos, Vec3

pos = BlockPos(16, 64, -1)
print(pos.chunk, pos.section, pos.local_x, pos.local_z, pos.local_y)
print(pos.to_vec3().distance_to(Vec3(0, 64, 0)))
print(pos.offset(0, -1, 0))
```

**Notes:** `BlockPos.chunk` uses floor division, so negative coordinates map correctly.
`Vec3.floored()` returns the block containing the point.

## `AABB`

Fields: `min_x`, `min_y`, `min_z`, `max_x`, `max_y`, `max_z`.

| Member | Summary |
|---|---|
| `from_center(center, half_width, height)` | Player-shaped box. |
| `min` / `max` / `center` | Corner and centre vectors. |
| `intersects(other)` | Closed-overlap test (touching faces do not intersect). |
| `translated(offset)` | Moved copy. |
| `expand(dx, dy, dz)` | Grow in every direction. |
| `contains(point)` | Inclusive containment. |

```python
from pyflayer.models import AABB, Vec3

box = AABB.from_center(Vec3(0.5, 64, 0.5), half_width=0.3, height=1.8)
print(box.min, box.max, box.contains(Vec3(0.5, 65, 0.5)))
```

## Enums

| Enum | Kind | Values |
|---|---|---|
| `Dimension` | `StrEnum` | Logical dimension identifiers. |
| `GameMode` | `IntEnum` | Vanilla game modes (wire values). |
| `Face` | `IntEnum` | Block face ordering; `offset` gives the adjacent unit step. |
| `Hand` | `IntEnum` | Interaction hand. |
| `Difficulty` | `IntEnum` | World difficulty. |
| `Pose` | `IntEnum` | Player pose. |
| `ConnectionState` | `StrEnum` | Protocol state names. |

```python
from pyflayer.models import Face

print(Face.UP, Face.UP.offset())      # Face.UP, (0, 1, 0)
```

## `ItemStack`

Immutable stack: `item_id`, `name`, `count`, `damage`, `nbt`. `EMPTY_ITEM` is the canonical empty
stack.

| Member | Summary |
|---|---|
| `empty` | True when count is zero / no item. |
| `with_count(count)` | Copy with a new count. |

```python
from pyflayer.models import ItemStack

stack = ItemStack(item_id=1, name="stone", count=64)
print(stack.empty, stack.with_count(1).count)
```

## Chat components

`ChatComponent` fields: `text`, `translate`, `with_args`, `extra`, `color`, `bold`, `italic`,
`underlined`, `strikethrough`, `obfuscated`.

| Member | Summary |
|---|---|
| `parse(raw)` | Parse JSON string/mapping/list into a component. |
| `plain_text(*, translate=None)` | Flatten to text, optionally mapping translation keys. |
| `to_json()` | Serialize to a minimal dict. |
| `chat_component_from_json(data)` | Parse bytes/str, falling back to literal text. |
| `plain_text_from_json(data)` | Parse and flatten. |

```python
from pyflayer.models import ChatComponent

component = ChatComponent.parse({"text": "Hello ", "extra": [{"text": "world", "color": "red"}]})
print(component.plain_text())
```

## `ChatMessage`

Fields: `content`, `sender`, `position` (`"chat"`, `"system"`, `"action_bar"`), `is_whisper`,
`component`, `raw`. `str(message)` renders `<sender> content` or just content.

## Cross-layer protocols

`BlockMatcher`, `WorldReader`, `PacketSink`, `Dispatcher`, `ActionHost` define structural surfaces
used between layers. They are `typing.Protocol` classes: implement the methods, no inheritance
required.

## Exhaustive reference

::: pyflayer.models.vec3

::: pyflayer.models.aabb

::: pyflayer.models.items

::: pyflayer.models.enums

::: pyflayer.models.text

::: pyflayer.models.chat

::: pyflayer.models.protocols

## Next steps

- [Data and versions](data.md)
- [World API](world.md)
- [Glossary](../../glossary.md)
