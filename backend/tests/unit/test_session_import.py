from __future__ import annotations

import json
import stat
from datetime import datetime, timedelta, timezone

import pytest

from app.config import Settings
from app.platforms import PLATFORM_BY_ID
from app.services.session_import import (
    CookieImportError,
    import_session,
    normalise_cookies,
)
from app.services.sessions import meta_path, session_state


def settings_for(tmp_path) -> Settings:
    settings = Settings(data_dir=tmp_path / "data")
    settings.ensure_dirs()
    return settings


def future_epoch(days: int = 30) -> int:
    return int((datetime.now(timezone.utc) + timedelta(days=days)).timestamp())


def linkedin_cookie(**overrides):
    cookie = {
        "name": "li_at",
        "value": "secret-token",
        "domain": ".linkedin.com",
        "path": "/",
        "expirationDate": future_epoch(),
        "httpOnly": True,
        "secure": True,
        "sameSite": "no_restriction",
        "session": False,
        "hostOnly": False,
        "storeId": "0",
    }
    cookie.update(overrides)
    return cookie


def test_import_cookie_editor_export(tmp_path):
    settings = settings_for(tmp_path)
    platform = PLATFORM_BY_ID["linkedin"]
    raw = json.dumps(
        [
            linkedin_cookie(),
            {
                "name": "NID",
                "value": "google",
                "domain": ".google.com",
                "path": "/",
                "secure": True,
            },
        ]
    )

    imported = import_session(settings, platform, raw, "Brave")

    assert imported == 1
    path = settings.sessions_dir / "linkedin.json"
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert [cookie["name"] for cookie in stored["cookies"]] == ["li_at"]
    cookie = stored["cookies"][0]
    assert cookie["sameSite"] == "None"
    assert cookie["expires"] > 0
    assert cookie["httpOnly"] is True

    meta = json.loads(meta_path(settings, "linkedin").read_text(encoding="utf-8"))
    assert meta["method"] == "imported"
    assert meta["browser"] == "Brave"

    state = session_state(settings, "linkedin")
    assert state.status == "saved"
    assert state.logged_in is True
    assert state.expired is False
    assert state.expires_at is not None


def test_import_storage_state_shape(tmp_path):
    settings = settings_for(tmp_path)
    raw = json.dumps({"cookies": [linkedin_cookie()], "origins": []})
    imported = import_session(settings, PLATFORM_BY_ID["linkedin"], raw)
    assert imported == 1
    assert session_state(settings, "linkedin").logged_in is True


def test_normalise_maps_session_cookies_and_same_site():
    cookies = normalise_cookies(
        [
            linkedin_cookie(
                name="session-cookie",
                session=True,
                expirationDate=None,
                sameSite="lax",
            ),
            linkedin_cookie(name="strict", sameSite="strict"),
            linkedin_cookie(name="none", sameSite="unspecified"),
        ],
        ("linkedin.com",),
    )
    by_name = {cookie["name"]: cookie for cookie in cookies}
    assert by_name["session-cookie"]["expires"] == -1
    assert by_name["session-cookie"]["sameSite"] == "Lax"
    assert by_name["strict"]["sameSite"] == "Strict"
    assert by_name["none"]["sameSite"] == "Lax"


def test_import_rejects_unrelated_and_invalid_exports(tmp_path):
    settings = settings_for(tmp_path)
    platform = PLATFORM_BY_ID["linkedin"]

    with pytest.raises(CookieImportError):
        import_session(
            settings,
            platform,
            json.dumps(
                [
                    {
                        "name": "NID",
                        "value": "x",
                        "domain": ".google.com",
                        "path": "/",
                    }
                ]
            ),
        )

    with pytest.raises(CookieImportError):
        import_session(settings, platform, "not json")

    with pytest.raises(CookieImportError):
        import_session(settings, platform, "[]")


def test_expired_import_is_reported(tmp_path):
    settings = settings_for(tmp_path)
    raw = json.dumps([linkedin_cookie(expirationDate=future_epoch(-1))])
    import_session(settings, PLATFORM_BY_ID["linkedin"], raw)

    state = session_state(settings, "linkedin")
    assert state.status == "saved"
    assert state.expired is True
    assert state.logged_in is False


def test_imported_files_are_private(tmp_path):
    settings = settings_for(tmp_path)
    import_session(
        settings,
        PLATFORM_BY_ID["linkedin"],
        json.dumps([linkedin_cookie()]),
        "Brave",
    )
    path = settings.sessions_dir / "linkedin.json"
    meta = meta_path(settings, "linkedin")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(meta.stat().st_mode) == 0o600
