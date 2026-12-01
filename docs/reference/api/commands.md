---
description: API reference for commands.Bot, Command/Group, Context, cogs, converters, checks, cooldowns, flags, help and errors.
---

# Commands API

## What you'll learn

- How to construct a command bot and register commands and groups.
- The `Context`, `Command` and `Cog` surfaces.
- Converter, check, cooldown, flag and help helpers.
- The command-layer exception tree.

## `commands.Bot`

`pyflayer.ext.commands.Bot` subclasses `pyflayer.Bot`.

```python
Bot(
    username=None,
    *,
    prefix=None,
    command_prefix=<missing>,
    trigger=None,
    case_insensitive=True,
    owner_ids=(),
    help_command=True,
    **bot_kwargs,
)
```

| Parameter | Type | Default | Description |
|---|---|---|---|
| `prefix` | `str \| Collection[str] \| None` | `None` | One prefix or several. |
| `command_prefix` | — | sentinel | **Rejected** with `CommandPrefixError`; use `prefix`. |
| `trigger` | `str \| re.Pattern \| None` | `None` | Regex allowed at the start of a public line. |
| `case_insensitive` | `bool` | `True` | Case-fold command lookup. |
| `owner_ids` | `Collection[str]` | `()` | Names accepted by `is_owner()`. |
| `help_command` | `bool` | `True` | Add the built-in `help`. |

| Method | Summary |
|---|---|
| `await process_message(message)` | Apply address rules to a `ChatMessage`. |
| `await dispatch_command(text, *, author=None, is_whisper=False, message=None, prefix=None)` | Dispatch directly. |
| `add_command(cmd)` / `remove_command(name)` / `get_command(name)` | Manage top-level commands. |
| `walk_commands()` | Every command including subcommands. |
| `command(**attrs)` / `group(**attrs)` | Decorators that register on this bot. |
| `on_command_error(coro)` | Bot-wide error handler decorator. |
| `await add_cog(cog, *, override=False)` / `await remove_cog(name)` | Cog lifecycle. |
| `await load_extension(name, *, package=None)` / `unload_extension` / `reload_extension` | Atomic extensions. |
| `get_player(name)` / `player_names` | Tab-list lookup. |

**Raises:** `CommandPrefixError`, `CommandNotFound`, `Extension*` errors, plus the underlying bot
errors.

```python
from pyflayer.ext import commands

bot = commands.Bot("Steve", host="127.0.0.1", prefix="!")
await bot.dispatch_command("help", author="console")
```

## Address rules

A message dispatches when it is a whisper, starts with a prefix, matches the trigger, or names the
bot as a token (`Steve`, `@Steve`, `<Steve>`). Prefixes are stripped; a leading `:` or `,` after a
name mention is stripped as well.

## `Command` and `Group`

| Member | Summary |
|---|---|
| `name`, `aliases`, `brief`, `description`, `hidden`, `enabled`, `cog` | Metadata. |
| `await prepare(ctx)` | Parse/convert arguments, run checks and cooldowns. |
| `await can_run(ctx)` | Command, cog and concurrency checks. |
| `await invoke(ctx)` | Before hooks, body, after hooks. |
| `qualified_name` | `"group sub"` for subcommands. |
| `short_doc` | First line of description. |
| `.error(coro)`, `.before_invoke(coro)`, `.after_invoke(coro)` | Per-command hooks. |

`Group` adds `add_command`, `get_command`, `command`, `group`, `walk_commands`, and
`invoke_without_command`.

Decorators:

```python
command(name=None, *, aliases=(), brief=None, description=None, hidden=False, enabled=True, cls=Command, **attrs)
group(name=None, *, invoke_without_command=False, aliases=(), brief=None, description=None, hidden=False, **attrs)
```

## `Context`

Fields: `bot`, `message`, `author`, `sender_name`, `invoked_with`, `command`, `view`, `is_whisper`,
`prefix`.

| Method | Summary |
|---|---|
| `await reply(content, *, whisper=None)` | Reply to the invoker. |
| `await send(content)` | Public chat; leading `/` stripped. |

## Cogs

`Cog(bot)` exposes `get_commands`, `get_listeners`, `get_loops`, `qualified_name`, and async hooks
`cog_load`, `cog_unload`, `cog_check`, `cog_before_invoke`, `cog_after_invoke`,
`cog_command_error`. `CogMeta` collects declarations. `listener(name=None)` marks an event method;
`@Cog.listener()` is the class-bound form.

```python
class Ping(commands.Cog):
    @commands.command()
    async def ping(self, ctx: commands.Context) -> None:
        await ctx.reply("pong")

await bot.add_cog(Ping(bot))
```

## Converters

| Symbol | Summary |
|---|---|
| `Converter` | Protocol with `async convert(ctx, argument)`. |
| `Greedy[T]` | Consume remaining tokens. |
| `Range[int, low, high]` | Bounded numeric. |
| `IdentityConverter` | Return the argument. |
| `convert(ctx, converter, argument)` | Apply a converter. |
| `resolve_converter(annotation)` | Map an annotation to a converter. |

## Checks

| Symbol | Summary |
|---|---|
| `check(predicate)` | Custom predicate. |
| `check_any(*predicates)` | Any predicate passes. |
| `is_owner()` | Author in `owner_ids`. |
| `in_dimension(*ids)` | Current dimension matches. |
| `requires_idle()` | Scheduler is idle. |
| `has_player_nearby(distance)` | A tracked player is close. |
| `cooldown(rate, per, type=default)` | Token-bucket cooldown. |
| `max_concurrency(number, per=default, *, wait=False)` | Limit concurrent invocations. |

`BucketType` keys rate limits. `Cooldown` and `CooldownMapping` expose `update(ctx)` (retry-after or
`None`) and `reset()`.

## Flags

`Flag(default, converter=None, description=None)` declares a `--name value` option on a
`FlagConverter` subclass. `parse_flags(schema, argument)` parses without a context.

```python
class Opts(commands.FlagConverter):
    depth: int = commands.flag(default=3)
    ore: str = commands.flag(default="stone")
```

## Help

`format_help(bot, command=None) -> str` renders one command or the full list. `HelpCommand` is the
built-in `help` command wrapping it.

## Errors

`CommandError` → `CommandPrefixError`, `CommandNotFound`, `DisabledCommand`, `UserInputError` →
`MissingRequiredArgument`, `BadArgument`, `TooManyArguments`, `BadUnionArgument`,
`ConversionError`; `CheckFailure` → `NotOwner`, `CheckAnyFailure`, `CommandOnCooldown`,
`MaxConcurrencyReached`; `CommandInvokeError`; `ExtensionError` → `ExtensionNotLoaded`,
`ExtensionAlreadyLoaded`, `ExtensionFailed`.

## Exhaustive reference

::: pyflayer.ext.commands.bot

::: pyflayer.ext.commands.core

::: pyflayer.ext.commands.context

::: pyflayer.ext.commands.cog

::: pyflayer.ext.commands.converters

::: pyflayer.ext.commands.checks

::: pyflayer.ext.commands.flags

::: pyflayer.ext.commands.help

::: pyflayer.ext.commands.view

::: pyflayer.ext.commands.errors

## Next steps

- [Concepts: commands, cogs and extensions](../../concepts/commands.md)
- [Tasks API](tasks.md)
- [Cookbook](../../cookbook.md)
