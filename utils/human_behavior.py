"""
Helpers that make a Playwright session behave less like a scripted bot:
randomized delays, human-ish mouse movement, and gentle scrolling.
None of this defeats platform security — it just avoids the most obvious
scripted-automation signals (uniform timing, teleporting cursor, zero scroll).
"""

import asyncio
import random


async def human_delay(min_sec: float = 1.2, max_sec: float = 3.5):
    await asyncio.sleep(random.uniform(min_sec, max_sec))


async def human_type(locator, text: str):
    """Types character-by-character with small random gaps, like a person."""
    for ch in text:
        await locator.type(ch, delay=random.randint(60, 180))


async def human_mouse_move(page, x: int, y: int, steps: int = None):
    steps = steps or random.randint(15, 30)
    await page.mouse.move(x, y, steps=steps)


async def human_scroll(page, distance: int = None):
    distance = distance or random.randint(200, 600)
    await page.mouse.wheel(0, distance)
    await asyncio.sleep(random.uniform(0.3, 0.8))


class RateLimiter:
    """Caps actions/hour so throughput looks plausibly human."""

    def __init__(self, max_per_hour: int):
        self.max_per_hour = max_per_hour
        self._timestamps: list[float] = []

    async def wait_for_slot(self):
        import time
        now = time.time()
        self._timestamps = [t for t in self._timestamps if now - t < 3600]
        if len(self._timestamps) >= self.max_per_hour:
            sleep_for = 3600 - (now - self._timestamps[0])
            await asyncio.sleep(max(sleep_for, 0))
        self._timestamps.append(time.time())
