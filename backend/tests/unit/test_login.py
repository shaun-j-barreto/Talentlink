from __future__ import annotations

import asyncio
from typing import Any

from playwright.async_api import Error as PlaywrightError

from app.config import Settings
from app.services.login import LoginManager, launch_login_browser


class FakeBrowser:
    def __init__(self, label: str):
        self.label = label


class FakeLauncher:
    def __init__(self, label: str):
        self.label = label
        self.calls: list[dict[str, Any]] = []

    async def launch(self, **kwargs: Any) -> FakeBrowser:
        self.calls.append(kwargs)
        return FakeBrowser(self.label)


class FakeChromiumLauncher(FakeLauncher):
    def __init__(self, fail_channel: bool = False):
        super().__init__("chromium")
        self.fail_channel = fail_channel

    async def launch(self, **kwargs: Any) -> FakeBrowser:
        self.calls.append(kwargs)
        if self.fail_channel and "channel" in kwargs:
            raise PlaywrightError("Chrome is not installed")
        return FakeBrowser(self.label)


class FakePlaywright:
    def __init__(self, fail_chrome: bool = False):
        self.firefox = FakeLauncher("firefox")
        self.chromium = FakeChromiumLauncher(fail_channel=fail_chrome)


class FakeContext:
    def __init__(self, cookies: list[dict[str, Any]]):
        self._cookies = cookies

    async def cookies(self) -> list[dict[str, Any]]:
        return self._cookies


def manager(tmp_path) -> LoginManager:
    settings = Settings(data_dir=tmp_path / "data")
    settings.ensure_dirs()
    return LoginManager(settings)


async def test_logged_in_detects_platform_cookie(tmp_path):
    login = manager(tmp_path)
    linked_in = FakeContext([{"name": "li_at", "value": "token"}])
    assert await login._logged_in(linked_in, "linkedin") is True

    anonymous = FakeContext([{"name": "lang", "value": "v=2"}])
    assert await login._logged_in(anonymous, "linkedin") is False

    # Platforms without a known auth cookie rely on a manual "Save session".
    other = FakeContext([{"name": "anything", "value": "value"}])
    assert await login._logged_in(other, "naukri") is False


def test_request_save_needs_an_open_window(tmp_path):
    login = manager(tmp_path)
    assert login.request_save("linkedin") is False

    login._save_events["linkedin"] = asyncio.Event()
    assert login.request_save("linkedin") is True
    assert login._save_events["linkedin"].is_set()


def test_reset_state_clears_failed_attempt(tmp_path):
    login = manager(tmp_path)
    login._states["linkedin"] = "failed"
    login._messages["linkedin"] = "Could not sign in"
    login.reset_state("linkedin")
    assert login.state("linkedin") == ("idle", None)


async def test_login_browser_defaults_to_chromium():
    playwright = FakePlaywright()
    browser, label = await launch_login_browser(playwright, "chromium")
    assert label == "Chromium"
    assert browser.label == "chromium"
    assert playwright.chromium.calls[0] == {"headless": False}
    assert playwright.firefox.calls == []


async def test_login_browser_can_use_firefox():
    playwright = FakePlaywright()
    _browser, label = await launch_login_browser(playwright, "firefox")
    assert label == "Firefox"
    assert "firefox_user_prefs" in playwright.firefox.calls[0]
    assert playwright.chromium.calls == []


async def test_login_browser_prefers_system_chrome():
    playwright = FakePlaywright()
    _browser, label = await launch_login_browser(playwright, "chrome")
    assert label == "Google Chrome"
    assert playwright.chromium.calls[0]["channel"] == "chrome"


async def test_login_browser_falls_back_when_chrome_missing():
    playwright = FakePlaywright(fail_chrome=True)
    browser, label = await launch_login_browser(playwright, "chrome")
    assert label == "Chromium"
    assert browser.label == "chromium"
    assert playwright.chromium.calls[0]["channel"] == "chrome"
    assert "channel" not in playwright.chromium.calls[1]


async def test_clear_removes_saved_state(tmp_path):
    login = manager(tmp_path)
    path = login.storage_path("linkedin")
    path.write_text("{}", encoding="utf-8")
    assert login.state("linkedin")[0] == "idle"
    assert login.clear("linkedin") is True
    assert not path.exists()
    assert login.clear("linkedin") is False
