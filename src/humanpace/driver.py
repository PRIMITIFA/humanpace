"""Sync and async Playwright drivers that walk the plans from ``plan.py``."""

from __future__ import annotations

import asyncio
import random
import time
from typing import Any, Optional, Tuple, Union

from .plan import Point, click_point, mouse_path, typing_plan

Target = Union[str, Any]  # a CSS/text selector, or a Playwright Locator


class _Base:
    """Options and planning shared by both drivers.

    Args:
        page: a Playwright ``Page`` (sync or async, matching the class).
        seed: set it for reproducible paths and timings.
        speed: 1.0 is a relaxed human; 2.0 is twice as fast; 0.5 is slow.
        wpm: typing speed in words per minute at ``speed=1``.
        typo_rate: chance per letter of a typo that is noticed and corrected.
        overshoot: let long mouse moves overshoot the target slightly.
        start: where the cursor is assumed to be (default: random in viewport).
    """

    def __init__(
        self,
        page: Any,
        *,
        seed: Optional[int] = None,
        speed: float = 1.0,
        wpm: float = 55.0,
        typo_rate: float = 0.0,
        overshoot: bool = True,
        start: Optional[Tuple[float, float]] = None,
    ) -> None:
        self.page = page
        self.rng = random.Random(seed)
        self.speed = speed
        self.wpm = wpm
        self.typo_rate = typo_rate
        self.overshoot = overshoot
        vp = page.viewport_size or {"width": 1280, "height": 720}
        self.pos: Point = start or (
            self.rng.uniform(0.2, 0.8) * vp["width"],
            self.rng.uniform(0.2, 0.8) * vp["height"],
        )

    def _locator(self, target: Target) -> Any:
        return self.page.locator(target) if isinstance(target, str) else target

    def _path(self, end: Point, width: float = 40.0) -> list:
        steps = mouse_path(
            self.pos, end, self.rng, speed=self.speed, target_width=width, overshoot=self.overshoot
        )
        self.pos = end
        return steps

    def _typing(self, text: str) -> list:
        return typing_plan(text, self.rng, wpm=self.wpm, speed=self.speed, typo_rate=self.typo_rate)

    def _pause_time(self, lo: float, hi: float) -> float:
        return self.rng.uniform(lo, hi) / max(self.speed, 0.01)


class Human(_Base):
    """Synchronous driver: ``Human(page).click("#go")``."""

    def move_to(self, x: float, y: float) -> None:
        for s in self._path((x, y)):
            time.sleep(s.delay)
            self.page.mouse.move(s.x, s.y)

    def click(self, target: Target, *, button: str = "left") -> None:
        loc = self._locator(target)
        loc.scroll_into_view_if_needed()
        box = loc.bounding_box()
        if box is None:
            raise ValueError(f"{target!r} has no bounding box (is it visible?)")
        x, y = click_point(box, self.rng)
        for s in self._path((x, y), min(box["width"], box["height"])):
            time.sleep(s.delay)
            self.page.mouse.move(s.x, s.y)
        time.sleep(self._pause_time(0.04, 0.14))
        self.page.mouse.down(button=button)
        time.sleep(self._pause_time(0.05, 0.12))
        self.page.mouse.up(button=button)

    def double_click(self, target: Target, *, button: str = "left") -> None:
        self.click(target, button=button)
        time.sleep(self._pause_time(0.05, 0.12))
        self.page.mouse.down(button=button)
        time.sleep(self._pause_time(0.04, 0.10))
        self.page.mouse.up(button=button)

    def right_click(self, target: Target) -> None:
        self.click(target, button="right")

    def scroll(self, dy: float, *, steps: int = 8) -> None:
        """Scroll vertically by ``dy`` pixels in eased wheel steps."""
        if dy == 0:
            return
        n = max(1, steps)
        prev = 0.0
        for i in range(1, n + 1):
            t = i / n
            eased = t * t * (3.0 - 2.0 * t)
            target = dy * eased
            delta = target - prev
            prev = target
            self.page.mouse.wheel(0, delta)
            time.sleep(self._pause_time(0.015, 0.045))

    def type(self, target: Optional[Target], text: str, *, click: bool = True) -> None:
        """Type ``text``. Clicks ``target`` first unless ``click=False``/``target=None``."""
        if target is not None and click:
            self.click(target)
            time.sleep(self._pause_time(0.1, 0.35))
        for s in self._typing(text):
            time.sleep(s.delay)
            if s.kind == "backspace":
                self.page.keyboard.press("Backspace")
            elif s.text == "\n":
                self.page.keyboard.press("Enter")
            else:
                self.page.keyboard.type(s.text)


class AsyncHuman(_Base):
    """Async driver: ``await AsyncHuman(page).click("#go")``."""

    async def move_to(self, x: float, y: float) -> None:
        for s in self._path((x, y)):
            await asyncio.sleep(s.delay)
            await self.page.mouse.move(s.x, s.y)

    async def click(self, target: Target, *, button: str = "left") -> None:
        loc = self._locator(target)
        await loc.scroll_into_view_if_needed()
        box = await loc.bounding_box()
        if box is None:
            raise ValueError(f"{target!r} has no bounding box (is it visible?)")
        x, y = click_point(box, self.rng)
        for s in self._path((x, y), min(box["width"], box["height"])):
            await asyncio.sleep(s.delay)
            await self.page.mouse.move(s.x, s.y)
        await asyncio.sleep(self._pause_time(0.04, 0.14))
        await self.page.mouse.down(button=button)
        await asyncio.sleep(self._pause_time(0.05, 0.12))
        await self.page.mouse.up(button=button)

    async def double_click(self, target: Target, *, button: str = "left") -> None:
        await self.click(target, button=button)
        await asyncio.sleep(self._pause_time(0.05, 0.12))
        await self.page.mouse.down(button=button)
        await asyncio.sleep(self._pause_time(0.04, 0.10))
        await self.page.mouse.up(button=button)

    async def right_click(self, target: Target) -> None:
        await self.click(target, button="right")

    async def scroll(self, dy: float, *, steps: int = 8) -> None:
        """Scroll vertically by ``dy`` pixels in eased wheel steps."""
        if dy == 0:
            return
        n = max(1, steps)
        prev = 0.0
        for i in range(1, n + 1):
            t = i / n
            eased = t * t * (3.0 - 2.0 * t)
            target = dy * eased
            delta = target - prev
            prev = target
            await self.page.mouse.wheel(0, delta)
            await asyncio.sleep(self._pause_time(0.015, 0.045))

    async def type(self, target: Optional[Target], text: str, *, click: bool = True) -> None:
        if target is not None and click:
            await self.click(target)
            await asyncio.sleep(self._pause_time(0.1, 0.35))
        for s in self._typing(text):
            await asyncio.sleep(s.delay)
            if s.kind == "backspace":
                await self.page.keyboard.press("Backspace")
            elif s.text == "\n":
                await self.page.keyboard.press("Enter")
            else:
                await self.page.keyboard.type(s.text)
