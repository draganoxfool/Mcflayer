from __future__ import annotations

import asyncio
import re
from typing import Any

import pytest

from pyflayer.actions import ActionFacade
from pyflayer.actions.scheduler import ActionScheduler
from pyflayer.automation import (
    AntiAFK,
    ChatAutomation,
    Gatherer,
    LobbyNavigator,
    MobFarmer,
)
from pyflayer.bot.inventory import Inventory
from pyflayer.data import McData
from pyflayer.events.bus import EventBus
from pyflayer.events.catalog import ChatEvent
from pyflayer.models.chat import ChatMessage
from pyflayer.models.vec3 import BlockPos, Vec3
from pyflayer.world.block import BlockState
from pyflayer.world.entities import EntityTracker

MC = McData.load("1.8.9")
STONE = 16


class InstantClock:
    def __init__(self) -> None:
        self.value = 0.0

    def monotonic(self) -> float:
        return self.value

    def now(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds

    async def sleep(self, seconds: float) -> None:
        self.value += seconds
        await asyncio.sleep(0)

    async def sleep_until(self, deadline: float) -> None:
        self.value = max(self.value, deadline)
        await asyncio.sleep(0)


class FlatWorld:
    min_y = 0
    height = 256
    mc = MC

    def block_at(self, pos: BlockPos) -> BlockState:
        return BlockState.from_legacy(STONE, MC)


class FakeBot:
    def __init__(self) -> None:
        self.clock = InstantClock()
        self.events = EventBus(clock=self.clock)
        self.world = FlatWorld()
        self.position = Vec3(0.5, 64.0, 0.5)
        self.dead = False
        self.connected = True
        self.username = "Bot"
        self.yaw = 0.0
        self.pitch = 0.0
        self.game_mode = 1
        self.entities = EntityTracker(MC)
        self.inventory = Inventory()
        self.movement = (0.0, 0.0)
        self.jumps = 0
        self.broke: list[BlockPos] = []
        self.sent: list[tuple[str, dict[str, Any]]] = []
        self.commands: list[str] = []
        self.chats: list[str] = []
        self.blocks: list[BlockPos] = []
        self.scheduler = ActionScheduler(self, clock=self.clock)
        self.actions = ActionFacade(self)

    def find_blocks(self, matching: str, *, within: float = 32.0, count: int = 1) -> list[BlockPos]:
        del matching, within
        return [pos for pos in self.blocks if pos not in self.broke][:count]

    def set_movement(
        self,
        forward: float = 0.0,
        strafe: float = 0.0,
        *,
        sprint: bool = False,
        sneak: bool = False,
    ) -> None:
        del sprint, sneak
        self.movement = (forward, strafe)

    def stop_movement(self) -> None:
        self.movement = (0.0, 0.0)

    def look(self, *, yaw: float | None = None, pitch: float | None = None) -> None:
        self.yaw = self.yaw if yaw is None else yaw
        self.pitch = self.pitch if pitch is None else pitch

    def jump(self) -> None:
        self.jumps += 1

    async def select_hotbar(self, slot: int) -> None:
        self.inventory.held_slot = slot

    async def click_slot(self, slot: int, **kwargs: Any) -> int:
        del slot, kwargs
        return 1

    async def break_block(self, pos: BlockPos, **kwargs: Any) -> None:
        del kwargs
        self.broke.append(pos)

    async def place_block(self, pos: BlockPos, **kwargs: Any) -> None:
        del kwargs

    async def use_item(self) -> None:
        return None

    async def swing_arm(self) -> None:
        return None

    async def _send_play(self, name: str, fields: dict[str, Any]) -> None:
        self.sent.append((name, fields))

    async def chat(self, message: str) -> None:
        self.chats.append(message)

    async def send_command(self, command: str) -> None:
        self.commands.append(command)

    async def wait_for(
        self,
        event: type,
        *,
        check: Any = None,
        timeout: float | None = None,  # noqa: ASYNC109 - mirrors the Bot API
    ) -> Any:
        return await self.events.wait_for(event, check=check, timeout=timeout)


@pytest.mark.asyncio
async def test_antiafk_run_once_changes_look() -> None:
    bot = FakeBot()
    afk = AntiAFK(bot, interval=1.0, actions=("look",))
    assert await afk.run_once() is True
    assert bot.yaw == pytest.approx(20.0)
    assert afk.runs == 1


@pytest.mark.asyncio
async def test_chat_automation_matches_and_respects_once_and_cooldown() -> None:
    bot = FakeBot()
    automation = ChatAutomation(bot)
    seen: list[str] = []

    @automation.on(r"hello (?P<name>\w+)")
    async def hello(event: ChatEvent, match: re.Match[str]) -> None:
        seen.append(match["name"])

    automation.start()
    event = ChatEvent(ChatMessage("hello Alex", sender="Steve"))
    await automation.handle(event)
    await automation.handle(event)
    assert seen == ["Alex", "Alex"]

    automation.clear()

    @automation.on(r"once", once=True)
    async def once(event: ChatEvent, match: re.Match[str]) -> None:
        seen.append("once")

    await automation.handle(ChatEvent(ChatMessage("once", sender="Steve")))
    await automation.handle(ChatEvent(ChatMessage("once", sender="Steve")))
    assert seen.count("once") == 1

    automation.clear()
    automation.add(r"tick", lambda event, match: seen.append("tick"), cooldown=5.0)
    await automation.handle(ChatEvent(ChatMessage("tick", sender="Steve")))
    await automation.handle(ChatEvent(ChatMessage("tick", sender="Steve")))
    assert seen.count("tick") == 1
    automation.stop()


@pytest.mark.asyncio
async def test_chat_automation_ignores_own_messages() -> None:
    bot = FakeBot()
    automation = ChatAutomation(bot, ignore_self=True)
    seen: list[str] = []
    automation.add(r".*", lambda event, match: seen.append(event.message.content))
    await automation.handle(ChatEvent(ChatMessage("hi", sender="Bot")))
    await automation.handle(ChatEvent(ChatMessage("hi", sender="Alex")))
    assert seen == ["hi"]


@pytest.mark.asyncio
async def test_gatherer_mines_nearest_target() -> None:
    bot = FakeBot()
    target = BlockPos(1, 64, 0)
    bot.blocks = [target]
    gatherer = Gatherer(bot, targets="stone", radius=8)
    result = await gatherer.run()
    assert result.mined == (target,)
    assert result.stopped == "no_targets"
    assert bot.broke == [target]


@pytest.mark.asyncio
async def test_gatherer_skips_unreachable_blocks() -> None:
    bot = FakeBot()
    bot.blocks = [BlockPos(1, 64, 0)]

    async def fail(*args: Any, **kwargs: Any) -> None:
        from pyflayer.errors import ActionFailed

        raise ActionFailed("nope")

    bot.break_block = fail  # type: ignore[method-assign]
    gatherer = Gatherer(bot, targets="stone", radius=8)
    result = await gatherer.run()
    assert result.mined == ()
    assert result.skipped == (BlockPos(1, 64, 0),)


@pytest.mark.asyncio
async def test_mob_farmer_kills_a_target() -> None:
    bot = FakeBot()
    entity = bot.entities.spawn(7, type_id=54, type_name="zombie", position=Vec3(1.5, 64.0, 0.5))
    hits = {"count": 0}
    original = bot._send_play

    async def remove_after_two(name: str, fields: dict[str, Any]) -> None:
        await original(name, fields)
        if name == "use_entity":
            hits["count"] += 1
            if hits["count"] >= 2:
                bot.entities.remove(entity.entity_id)

    bot._send_play = remove_after_two  # type: ignore[method-assign]
    farmer = MobFarmer(bot, mobs="zombie", max_kills=1, attack_interval=0.0)
    result = await farmer.run()
    assert result.kills == 1
    assert result.attacks >= 2
    assert result.stopped == "limit"


@pytest.mark.asyncio
async def test_lobby_navigator_waits_for_ready_message() -> None:
    bot = FakeBot()

    async def send_command(command: str) -> None:
        bot.commands.append(command)
        loop = asyncio.get_running_loop()
        loop.call_soon(
            bot.events.dispatch,
            ChatEvent(ChatMessage("Sent you to skyblock", sender=None)),
        )

    bot.send_command = send_command  # type: ignore[method-assign]
    nav = LobbyNavigator(bot, server_command="/server {server}", timeout=1.0)
    result = await nav.join("skyblock")
    assert result.joined is True
    assert result.reason == "ready"
    assert bot.commands == ["/server skyblock"]


@pytest.mark.asyncio
async def test_lobby_navigator_resends_queue_command() -> None:
    bot = FakeBot()

    async def send_command(command: str) -> None:
        bot.commands.append(command)
        loop = asyncio.get_running_loop()
        if command == "/server skyblock":
            loop.call_soon(
                bot.events.dispatch,
                ChatEvent(ChatMessage("You are in queue: position 12", sender=None)),
            )
            loop.call_soon(
                bot.events.dispatch,
                ChatEvent(ChatMessage("Connected to skyblock", sender=None)),
            )

    bot.send_command = send_command  # type: ignore[method-assign]
    nav = LobbyNavigator(
        bot,
        server_command="/server {server}",
        enqueue_command="/queue",
        timeout=1.0,
    )
    result = await nav.join("skyblock")
    assert result.joined is True
    assert "/queue" in bot.commands
