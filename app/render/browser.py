"""Playwright lifecycle.

One browser process, kept warm for the life of the app, with a single reused
context. Cold starts on free-tier hosting are a known pitfall (CLAUDE.md §8) —
launching Chromium per render costs 1-3s we don't need to spend.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

# Pamphlet canvas in CSS pixels; screenshots come out at 2x this.
VIEWPORT = {"width": 1080, "height": 1920}
DEVICE_SCALE_FACTOR = 2


class BrowserPool:
    def __init__(self) -> None:
        self._pw = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        if self._browser is not None:
            return
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(
            args=[
                "--allow-file-access-from-files",
                "--font-render-hinting=none",
                "--disable-lcd-text",
                # Standard container hardening: /dev/shm defaults to 64MB in
                # Docker and PaaS hosts don't let you raise it, so keep Chromium
                # off shared memory. Verified rendering at 512MB with these.
                "--disable-dev-shm-usage",
                "--disable-gpu",
            ],
        )
        self._context = await self._browser.new_context(
            viewport=VIEWPORT,
            device_scale_factor=DEVICE_SCALE_FACTOR,
        )

    async def stop(self) -> None:
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()
        self._pw = self._browser = self._context = None

    @asynccontextmanager
    async def page(self):
        """A fresh page on the warm context. Pages are cheap; browsers are not."""
        async with self._lock:
            if self._context is None:
                await self.start()
            assert self._context is not None
            page: Page = await self._context.new_page()
            try:
                yield page
            finally:
                await page.close()


pool = BrowserPool()
