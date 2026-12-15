from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from playwright.async_api import (
    Browser,
    BrowserContext,
    Error as PlaywrightError,
    Page,
    Playwright,
    async_playwright,
)

from ..config import Settings
from .errors import BrowserUnavailable

logger = logging.getLogger(__name__)

# Resource types that add noise and latency but are irrelevant for data
# extraction. The search pages are driven by their JSON API, so images,
# fonts and media can be dropped.
_SKIPPED_RESOURCES = {"image", "media", "font"}

_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) "
    "Gecko/20100101 Firefox/128.0"
)


class BrowserManager:
    """Lazily-launched shared Firefox instance.

    One browser is reused across searches and platforms. Each search gets a
    fresh context, optionally restored from a saved session file. Nothing is
    launched until an adapter actually needs a page, so the API and the demo
    platform stay usable without Playwright.
    """

    def __init__(self, settings: Settings):
        self._settings = settings
        self._lock = asyncio.Lock()
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    @property
    def started(self) -> bool:
        return self._browser is not None and self._browser.is_connected()

    async def _ensure_browser(self) -> Browser:
        async with self._lock:
            if self._browser is not None and self._browser.is_connected():
                return self._browser
            try:
                if self._playwright is None:
                    self._playwright = await async_playwright().start()
                if self._browser is not None:
                    try:
                        await self._browser.close()
                    except Exception:  # pragma: no cover - best effort cleanup
                        logger.debug("closing stale browser failed", exc_info=True)
                self._browser = await self._playwright.firefox.launch(
                    headless=self._settings.headless,
                    firefox_user_prefs={
                        "dom.webdriver.enabled": False,
                        "intl.accept_languages": "en-IN,en",
                    },
                )
            except PlaywrightError as exc:
                raise BrowserUnavailable(
                    "Firefox could not start. Install the Playwright build "
                    "with `make browsers` (or run `backend/.venv/bin/playwright "
                    "install firefox`). If this machine has no display, set "
                    "HEADLESS=true."
                ) from exc
            logger.info(
                "launched Firefox (headless=%s)", self._settings.headless
            )
            return self._browser

    @asynccontextmanager
    async def page(
        self, platform: str, *, session_file: Path | None = None
    ) -> AsyncIterator[Page]:
        browser = await self._ensure_browser()
        context = await self._new_context(browser, platform, session_file)
        try:
            page = await context.new_page()
            page.set_default_timeout(45_000)
            page.set_default_navigation_timeout(60_000)
            yield page
        finally:
            try:
                await context.close()
            except Exception:  # pragma: no cover - best effort cleanup
                logger.debug("closing browser context failed", exc_info=True)

    async def _new_context(
        self,
        browser: Browser,
        platform: str,
        session_file: Path | None,
    ) -> BrowserContext:
        options: dict[str, object] = {
            "locale": "en-IN",
            "timezone_id": self._settings.timezone,
            "viewport": {"width": 1440, "height": 960},
            "reduced_motion": "reduce",
            "user_agent": _USER_AGENT,
        }
        storage = session_file or (
            self._settings.sessions_dir / f"{platform}.json"
        )
        if storage.is_file():
            options["storage_state"] = str(storage)

        context = await browser.new_context(**options)  # type: ignore[arg-type]

        async def _route(route):
            if route.request.resource_type in _SKIPPED_RESOURCES:
                await route.abort()
            else:
                await route.continue_()

        await context.route("**/*", _route)
        return context

    async def stop(self) -> None:
        async with self._lock:
            if self._browser is not None:
                try:
                    await self._browser.close()
                except Exception:  # pragma: no cover - best effort cleanup
                    logger.debug("closing browser failed", exc_info=True)
                self._browser = None
            if self._playwright is not None:
                try:
                    await self._playwright.stop()
                except Exception:  # pragma: no cover - best effort cleanup
                    logger.debug("stopping Playwright failed", exc_info=True)
                self._playwright = None

    async def __aenter__(self) -> "BrowserManager":
        return self

    async def __aexit__(self, *_exc) -> None:
        await self.stop()
