from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright

from ..config import Settings
from ..utils import utc_now_iso
from .sessions import AUTH_COOKIES, meta_path

logger = logging.getLogger(__name__)

# Kept for callers/tests that imported the historical name.
LOGIN_COOKIES = AUTH_COOKIES

LOGIN_TIMEOUT_SECONDS = 300

_FIREFOX_PREFS = {
    "dom.webdriver.enabled": False,
    "intl.accept_languages": "en-IN,en",
}


async def launch_login_browser(
    playwright: Any, preferred: str
) -> tuple[Any, str]:
    """Launch a stable interactive browser for sign-in.

    The scraping adapters keep using the Playwright Firefox build, but that
    build identifies itself as Nightly, which some portals distrust for login.
    Chromium is used by default instead. ``chrome`` prefers a system-installed
    Google Chrome and falls back to bundled Chromium when it is unavailable.
    """

    if preferred == "firefox":
        browser = await playwright.firefox.launch(
            headless=False, firefox_user_prefs=_FIREFOX_PREFS
        )
        return browser, "Firefox"
    if preferred == "chrome":
        try:
            browser = await playwright.chromium.launch(
                headless=False, channel="chrome"
            )
            return browser, "Google Chrome"
        except PlaywrightError:
            logger.warning(
                "Google Chrome is not available; using bundled Chromium for login"
            )
    browser = await playwright.chromium.launch(headless=False)
    return browser, "Chromium"


class LoginManager:
    """Runs headed, manual sign-in flows and saves the browsing session.

    No credentials are captured. The user signs in inside a normal browser
    window; only the resulting cookies/local storage are written to the
    platform's session file so future searches can reuse it.
    """

    def __init__(self, settings: Settings):
        self._settings = settings
        self._states: dict[str, str] = {}
        self._messages: dict[str, str | None] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._save_events: dict[str, asyncio.Event] = {}

    def state(self, platform: str) -> tuple[str, str | None]:
        task = self._tasks.get(platform)
        if task is not None and not task.done():
            return "running", self._messages.get(platform)
        return self._states.get(platform, "idle"), self._messages.get(platform)

    def storage_path(self, platform: str) -> Path:
        return self._settings.sessions_dir / f"{platform}.json"

    def start(self, platform: str, login_url: str) -> str:
        task = self._tasks.get(platform)
        if task is not None and not task.done():
            return "running"
        if not login_url:
            self._states[platform] = "failed"
            self._messages[platform] = "This platform has no login URL."
            return "failed"
        self._states[platform] = "running"
        self._messages[platform] = (
            "A browser window opened. Sign in there; the session saves "
            "automatically when the login cookie appears, or press "
            "\"Save session\" in TalentLink."
        )
        self._save_events[platform] = asyncio.Event()
        self._tasks[platform] = asyncio.create_task(
            self._run(platform, login_url)
        )
        return "running"

    def request_save(self, platform: str) -> bool:
        event = self._save_events.get(platform)
        if event is None:
            return False
        event.set()
        return True

    def reset_state(self, platform: str) -> None:
        """Forget a previous failed attempt after a session is imported."""

        task = self._tasks.get(platform)
        if task is not None and not task.done():
            return
        self._states.pop(platform, None)
        self._messages.pop(platform, None)

    def clear(self, platform: str) -> bool:
        task = self._tasks.get(platform)
        if task is not None and not task.done():
            task.cancel()
        self._tasks.pop(platform, None)
        self._save_events.pop(platform, None)
        self._states.pop(platform, None)
        self._messages.pop(platform, None)
        removed = False
        for path in (self.storage_path(platform), meta_path(self._settings, platform)):
            if path.is_file():
                path.unlink(missing_ok=True)
                removed = True
        profile = self._settings.profiles_dir / platform
        if profile.is_dir():
            for child in profile.iterdir():
                if child.is_file():
                    child.unlink(missing_ok=True)
            try:
                profile.rmdir()
            except OSError:
                pass
            removed = True
        return removed

    async def shutdown(self) -> None:
        tasks = [task for task in self._tasks.values() if not task.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def login(self, platform: str, login_url: str) -> tuple[str, str | None]:
        """Run a login window and block until it finishes (CLI helper)."""

        state = self.start(platform, login_url)
        task = self._tasks.get(platform)
        if task is not None:
            await task
        return self.state(platform)

    def _write_meta(self, platform: str, method: str, browser: str) -> None:
        path = meta_path(self._settings, platform)
        payload = {
            "saved_at": utc_now_iso(),
            "method": method,
            "browser": browser,
        }
        try:
            path.write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )
        except OSError:  # pragma: no cover - best effort
            logger.debug("writing session metadata failed", exc_info=True)

    async def _run(self, platform: str, login_url: str) -> None:
        storage = self.storage_path(platform)
        save_event = self._save_events[platform]
        try:
            async with async_playwright() as playwright:
                browser, browser_label = await launch_login_browser(
                    playwright, self._settings.login_browser
                )
                if self.state(platform)[0] == "running":
                    self._messages[platform] = (
                        f"A {browser_label} window opened. Sign in there; the "
                        "session saves automatically when the login cookie "
                        "appears, or press \"Save session\" in TalentLink."
                    )
                try:
                    context = await browser.new_context(
                        locale="en-IN",
                        timezone_id=self._settings.timezone,
                        viewport={"width": 1280, "height": 900},
                        reduced_motion="reduce",
                    )
                    page = await context.new_page()
                    await page.goto(
                        login_url, wait_until="domcontentloaded", timeout=60_000
                    )
                    deadline = (
                        asyncio.get_running_loop().time() + LOGIN_TIMEOUT_SECONDS
                    )
                    while asyncio.get_running_loop().time() < deadline:
                        try:
                            detected = await self._logged_in(context, platform)
                        except PlaywrightError:
                            self._states[platform] = "failed"
                            self._messages[platform] = (
                                "The login window closed before a session was "
                                "saved. Try again."
                            )
                            return
                        if detected or save_event.is_set():
                            await asyncio.sleep(2)
                            await context.storage_state(path=str(storage))
                            self._write_meta(
                                platform,
                                "cookie" if detected else "manual",
                                browser_label,
                            )
                            self._states[platform] = "saved"
                            self._messages[platform] = (
                                "Session saved. Future searches will reuse it."
                            )
                            return
                        await asyncio.sleep(2)
                    self._states[platform] = "failed"
                    self._messages[platform] = (
                        "Login timed out after five minutes. Try again."
                    )
                finally:
                    try:
                        await browser.close()
                    except Exception:  # pragma: no cover - best effort cleanup
                        logger.debug("closing login browser failed", exc_info=True)
        except asyncio.CancelledError:
            self._states[platform] = "idle"
            self._messages[platform] = "Login cancelled."
            raise
        except Exception as exc:  # pragma: no cover - display-dependent
            self._states[platform] = "failed"
            self._messages[platform] = (
                "Could not open the login window. A desktop display is "
                f"required ({type(exc).__name__}: {exc})."
            )
            logger.warning("login window for %s failed: %s", platform, exc)

    async def _logged_in(self, context, platform: str) -> bool:
        cookies = await context.cookies()
        wanted = {name.casefold() for name in AUTH_COOKIES.get(platform, ())}
        if not wanted:
            # Unknown cookie: rely on the user pressing "Save session".
            return False
        return any(
            str(cookie.get("name") or "").casefold() in wanted
            and cookie.get("value")
            for cookie in cookies
        )


__all__ = ["LoginManager", "LOGIN_COOKIES"]
