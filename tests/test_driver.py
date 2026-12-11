"""Unit tests for Human and AsyncHuman driver actions."""

import asyncio
from types import SimpleNamespace

from humanpace import AsyncHuman, Human


class _FakeMouse:
    def __init__(self) -> None:
        self.events: list[tuple[str, object]] = []

    def move(self, x: float, y: float) -> None:
        self.events.append(("move", (x, y)))

    def down(self, *, button: str = "left") -> None:
        self.events.append(("down", button))

    def up(self, *, button: str = "left") -> None:
        self.events.append(("up", button))


class _FakeLocator:
    def scroll_into_view_if_needed(self) -> None:
        pass

    def bounding_box(self) -> dict[str, float]:
        return {"x": 10.0, "y": 20.0, "width": 100.0, "height": 40.0}


class _FakePage:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self) -> None:
        self.mouse = _FakeMouse()

    def locator(self, selector: str) -> _FakeLocator:
        return _FakeLocator()


class _FakeAsyncMouse:
    def __init__(self) -> None:
        self.events: list[tuple[str, object]] = []

    async def move(self, x: float, y: float) -> None:
        self.events.append(("move", (x, y)))

    async def down(self, *, button: str = "left") -> None:
        self.events.append(("down", button))

    async def up(self, *, button: str = "left") -> None:
        self.events.append(("up", button))


class _FakeAsyncLocator:
    async def scroll_into_view_if_needed(self) -> None:
        pass

    async def bounding_box(self) -> dict[str, float]:
        return {"x": 10.0, "y": 20.0, "width": 100.0, "height": 40.0}


class _FakeAsyncPage:
    viewport_size = {"width": 1280, "height": 720}

    def __init__(self) -> None:
        self.mouse = _FakeAsyncMouse()

    def locator(self, selector: str) -> _FakeAsyncLocator:
        return _FakeAsyncLocator()


def test_sync_double_click_and_right_click() -> None:
    page = _FakePage()
    h = Human(page, seed=1, speed=100, start=(0, 0))
    h.double_click("#btn")
    downs = [e for e in page.mouse.events if e[0] == "down"]
    ups = [e for e in page.mouse.events if e[0] == "up"]
    assert downs == [("down", "left"), ("down", "left")]
    assert ups == [("up", "left"), ("up", "left")]

    page.mouse.events.clear()
    h.right_click("#btn")
    assert [e for e in page.mouse.events if e[0] in ("down", "up")] == [
        ("down", "right"),
        ("up", "right"),
    ]


def test_async_double_click_and_right_click() -> None:
    async def run() -> None:
        page = _FakeAsyncPage()
        h = AsyncHuman(page, seed=2, speed=100, start=(0, 0))
        await h.double_click("#btn")
        downs = [e for e in page.mouse.events if e[0] == "down"]
        ups = [e for e in page.mouse.events if e[0] == "up"]
        assert downs == [("down", "left"), ("down", "left")]
        assert ups == [("up", "left"), ("up", "left")]

        page.mouse.events.clear()
        await h.right_click("#btn")
        assert [e for e in page.mouse.events if e[0] in ("down", "up")] == [
            ("down", "right"),
            ("up", "right"),
        ]

    asyncio.run(run())
