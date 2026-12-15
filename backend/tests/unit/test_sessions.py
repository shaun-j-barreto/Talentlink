from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from app.config import Settings
from app.services.sessions import meta_path, session_state


def settings_for(tmp_path) -> Settings:
    settings = Settings(data_dir=tmp_path / "data")
    settings.ensure_dirs()
    return settings


def write_state(settings: Settings, platform: str, expires: int) -> None:
    payload = {
        "cookies": [
            {
                "name": "li_at",
                "value": "token",
                "domain": ".linkedin.com",
                "path": "/",
                "expires": expires,
                "httpOnly": True,
                "secure": True,
                "sameSite": "None",
            }
        ],
        "origins": [],
    }
    (settings.sessions_dir / f"{platform}.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )


def future_epoch(days: int = 30) -> int:
    return int((datetime.now(timezone.utc) + timedelta(days=days)).timestamp())


def test_missing_session(tmp_path):
    state = session_state(settings_for(tmp_path), "linkedin")
    assert state.status == "missing"
    assert state.logged_in is False
    assert state.storage is None


def test_saved_cookie_is_logged_in(tmp_path):
    settings = settings_for(tmp_path)
    write_state(settings, "linkedin", future_epoch())
    state = session_state(settings, "linkedin")
    assert state.status == "saved"
    assert state.logged_in is True
    assert state.expired is False
    assert state.expires_at is not None
    assert state.saved_at is not None


def test_expired_cookie_is_not_logged_in(tmp_path):
    settings = settings_for(tmp_path)
    write_state(settings, "linkedin", future_epoch(-1))
    state = session_state(settings, "linkedin")
    assert state.status == "saved"
    assert state.expired is True
    assert state.logged_in is False


def test_manual_save_marks_session_trusted(tmp_path):
    settings = settings_for(tmp_path)
    (settings.sessions_dir / "naukri.json").write_text(
        json.dumps({"cookies": [], "origins": []}), encoding="utf-8"
    )
    meta_path(settings, "naukri").write_text(
        json.dumps({"saved_at": "2026-12-15T09:00:00+00:00", "method": "manual"}),
        encoding="utf-8",
    )
    state = session_state(settings, "naukri")
    assert state.status == "saved"
    assert state.logged_in is True
    assert state.saved_at == "2026-12-15T09:00:00+00:00"
    assert state.expires_at is None


def test_corrupt_session_file_is_not_logged_in(tmp_path):
    settings = settings_for(tmp_path)
    (settings.sessions_dir / "linkedin.json").write_text(
        "not json", encoding="utf-8"
    )
    state = session_state(settings, "linkedin")
    assert state.status == "saved"
    assert state.logged_in is False
    assert state.expired is False
