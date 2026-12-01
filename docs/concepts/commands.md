---
description: Commands, cogs, converters, checks, cooldowns, flags, help and atomic extensions.
---

# Commands, cogs and extensions

## What you'll learn

- How a chat line becomes a command (there is no required prefix).
- How to declare commands, groups, cogs, listeners and loops.
- How converters, checks, cooldowns and flags work.
- How to load, unload and reload extensions atomically.

!!! note "discord.py-inspired, not a port"
    The API will feel familiar, but this is not a drop-in discord.py replacement. There are no
    slash commands, interactions, views, webhooks or guild permissions. `command_prefix=` is
    rejected; use `prefix=`.

## Creating a command bot

```python
from pyflayer.ext import commands

bot = commands.Bot("Steve", host="127.0.0.1", prefix="!")

@bot.command(brief="Say hello")
async def hello(ctx: commands.Context, name: str = "world") -> None:
    await ctx.reply(f"Hello, {name}!")

await bot.connect()
await bot.run()
```

`commands.Bot` subclasses `pyflayer.Bot`, adds command dispatch, cogs, extensions and a chat
listener, and optionally a built-in `help` command.

## When is a message a command?

A chat line is dispatched when **any** of these is true:

1. It is a **whisper**; the whole body is the command text.
2. It starts with a configured **prefix** (`prefix="!"`).
3. It matches the configured **trigger** regex at the start.
4. It **mentions the bot's name** as a token (`Steve help`, `@Steve help`, `<Steve> help`).

```python
bot = commands.Bot("Steve", prefix=("!", "."), trigger=r"^bot[,:]?\s*")
```

| `prefix=` value | Behaviour |
|---|---|
| `None` (default) | Only whispers, triggers and name mentions dispatch. |
| `"!"` | `!help` works. |
| `("!", ".")` | Both prefixes accepted. |

The prefix is stripped and surrounding whitespace trimmed before lookup. Passing
`command_prefix=` raises `CommandPrefixError` immediately.

You can bypass address rules entirely:

```python
await bot.dispatch_command("hello Alex", author="console")
await bot.dispatch_command("roll 20", author="Alex", is_whisper=True)
```

This is how the offline demo and tests exercise commands without a server.

## Commands and groups

```python
@bot.command(aliases=["hi"])
async def hello(ctx: commands.Context, name: str = "world") -> None:
    await ctx.reply(f"Hello, {name}!")

@bot.group(invoke_without_command=True)
async def admin(ctx: commands.Context) -> None:
    await ctx.reply("admin: try 'admin kick <name>'")

@admin.command()
async def kick(ctx: commands.Context, name: str) -> None:
    await ctx.reply(f"(pretend) kicked {name}")
```

| Decorator | Result | Notes |
|---|---|---|
| `@bot.command(...)` | Top-level `Command` | `aliases`, `brief`, `description`, `hidden`, `enabled`. |
| `@bot.group(...)` | `Group` | `invoke_without_command` controls bare invocation. |
| `@group.command(...)` | Subcommand | Nested groups supported. |
| `bot.add_command(cmd)` | Register an existing command | Also used by extensions. |

## Context

`ctx` is the invocation state:

| Member | Meaning |
|---|---|
| `ctx.author` | Sender name, or `None` for console dispatch. |
| `ctx.sender_name` | Author or `"console"`. |
| `ctx.command` | The resolved command. |
| `ctx.invoked_with` | The name the caller typed. |
| `ctx.view` | Remaining argument cursor (`StringView`). |
| `ctx.is_whisper` | Whether the source was a whisper. |
| `ctx.prefix` | Matched prefix, if any. |
| `await ctx.reply(text)` | Reply to the invoker (whisper or public as appropriate). |
| `await ctx.send(text)` | Public chat; leading `/` is stripped. |

## Converters

Annotations are converted automatically.

```python
from pyflayer.ext import commands

@bot.command()
async def give(ctx: commands.Context, item: str, amount: commands.Range[int, 1, 64] = 1) -> None:
    await ctx.reply(f"giving {amount} x {item}")

from pyflayer.models import BlockPos

@bot.command()
async def walk(ctx: commands.Context, x: int, y: int, z: int) -> None:
    await bot.actions.goto(BlockPos(x, y, z))
```

| Annotation | Conversion |
|---|---|
| `str` | Identity. |
| `int`, `float`, `bool` | Standard conversion. |
| `commands.Range[int, 1, 64]` | Bounded numeric. |
| `commands.Greedy[T]` | Consumes remaining tokens, converting each. |
| `typing.Union[...]` / `A | B` | First converter that succeeds. |
| `FlagConverter` subclass | `--name value` keyword flags. |
| Custom `Converter` | Your async `convert(ctx, argument)`. |

Conversion failures raise `BadArgument` (or `BadUnionArgument`); missing arguments raise
`MissingRequiredArgument`; extras raise `TooManyArguments`.

## Checks

```python
from pyflayer.ext import commands

@bot.command()
@commands.is_owner()
async def shutdown(ctx: commands.Context) -> None:
    await ctx.reply("bye")
    await bot.close()

@bot.command()
@commands.in_dimension(0)
@commands.requires_idle()
@commands.has_player_nearby(8.0)
async def wave(ctx: commands.Context) -> None:
    await bot.actions.look(yaw=90.0)
```

| Check | Passes when |
|---|---|
| `@check(predicate)` | Your predicate returns true. |
| `@check_any(*preds)` | At least one predicate passes. |
| `@is_owner()` | Author is in `owner_ids`. |
| `@in_dimension(*ids)` | Bot is in one of the dimensions. |
| `@requires_idle()` | No action is running. |
| `@has_player_nearby(distance)` | A tracked player is within distance. |

Checks raise `CheckFailure` subclasses (`NotOwner`, `CheckAnyFailure`).

## Cooldowns and concurrency

```python
@bot.command()
@commands.cooldown(rate=2, per=10.0, type=commands.BucketType.player)
async def mine(ctx: commands.Context) -> None:
    ...

@bot.command()
@commands.max_concurrency(1, per=commands.BucketType.default, wait=True)
async def build(ctx: commands.Context) -> None:
    ...
```

A limited invocation raises `CommandOnCooldown` (with retry-after) or `MaxConcurrencyReached`.
Buckets can be keyed per user/player, channel-like scope, guild-like scope or globally; see
`BucketType`.

## Flags

```python
class MiningFlags(commands.FlagConverter):
    depth: int = commands.flag(default=3, description="blocks to dig down")
    ore: str = commands.flag(default="stone", description="block name")

@bot.command()
async def mine(ctx: commands.Context, flags: MiningFlags) -> None:
    await ctx.reply(f"mining {flags.depth} x {flags.ore}")
```

Usage: `mine --depth 5 --ore diamond_ore`.

## Cogs

A cog groups commands, listeners and loops.

```python
from pyflayer.ext import commands, tasks

class Greeter(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        super().__init__(bot)
        self.ticks = 0

    @commands.command(brief="Greet someone")
    async def greet(self, ctx: commands.Context, name: str = "world") -> None:
        await ctx.reply(f"Hello, {name}!")

    @commands.Cog.listener()
    async def on_physics_tick(self, event: object) -> None:
        self.ticks += 1

    @tasks.loop(ticks=100)
    async def report(self) -> None:
        await self.bot.chat(f"{self.ticks} ticks elapsed")

await bot.add_cog(Greeter(bot))
await bot.remove_cog("greeter")
```

Hooks: `cog_load`, `cog_unload`, `cog_check`, `cog_before_invoke`, `cog_after_invoke`,
`cog_command_error`.

## Extensions

An extension is a module with `setup(bot)` and optional `teardown(bot)`. Loading is atomic: if
`setup` raises, everything it registered is rolled back and `ExtensionFailed` is raised.

```python
# plugins/greeter.py
from pyflayer.ext import commands

class Greeter(commands.Cog):
    ...

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Greeter(bot))

async def teardown(bot: commands.Bot) -> None:
    await bot.remove_cog("greeter")
```

```python
await bot.load_extension("plugins.greeter")
await bot.unload_extension("plugins.greeter")
await bot.reload_extension("plugins.greeter")
```

| Error | Meaning |
|---|---|
| `ExtensionNotLoaded` | Unload/reload of a module that is not loaded. |
| `ExtensionAlreadyLoaded` | Loading the same module twice. |
| `ExtensionFailed` | Setup/teardown raised; state was rolled back. |

## Error handling

```python
@bot.on_command_error
async def on_command_error(ctx: commands.Context, error: Exception) -> None:
    await ctx.reply(f"error: {error}")

@hello.error
async def hello_error(ctx: commands.Context, error: Exception) -> None:
    await ctx.reply("hello failed")
```

Resolution order: bot-wide handler, then cog `cog_command_error`, then per-command handler, then a
logged warning.

## Help

```python
@bot.command()
async def help(ctx: commands.Context, command: str | None = None) -> None:
    await ctx.reply(commands.format_help(bot, bot.get_command(command) if command else None))
```

`HelpCommand` is added automatically unless `help_command=False`.

## Gotchas

| Symptom | Cause | Fix |
|---|---|---|
| Commands never fire | No prefix and no name mention. | Add `prefix=` or address the bot. |
| `CommandPrefixError` | Used `command_prefix=`. | Use `prefix=`. |
| Command runs but replies are silent | Bot is not connected. | `ctx.reply` needs a live client. |
| Extension changes not visible | Python module cached. | Use `reload_extension`, not `load_extension` twice. |
| Loop never runs | Cog loop not started. | Start it in `cog_load`/`__init__`, or use a standalone loop. |

## Next steps

- [Commands API](../reference/api/commands.md) — decorators, converters, errors.
- [Tasks and loops](tasks.md) — recurring cog behaviour.
- [Cookbook](../cookbook.md) — a complete cog recipe.
