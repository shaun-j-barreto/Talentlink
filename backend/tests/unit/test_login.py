from __future__ import annotations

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


async def test_clear_removes_saved_state(tmp_path):
    login = manager(tmp_path)
    path = login.storage_path("linkedin")
    path.write_text("{}", encoding="utf-8")
    assert login.state("linkedin")[0] == "idle"
    assert login.clear("linkedin") is True
    assert not path.exists()
    assert login.clear("linkedin") is False
