from __future__ import annotations

import asyncio
from typing import Any

from app.config import Settings
from app.services.login import LoginManager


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


async def test_clear_removes_saved_state(tmp_path):
    login = manager(tmp_path)
    path = login.storage_path("linkedin")
    path.write_text("{}", encoding="utf-8")
    assert login.state("linkedin")[0] == "idle"
    assert login.clear("linkedin") is True
    assert not path.exists()
    assert login.clear("linkedin") is False
