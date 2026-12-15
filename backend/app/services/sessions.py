from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from ..config import Settings

# Cookies that are only present after an interactive sign-in. Platforms
# without a known cookie still support login: the user signs in and presses
# "Save session", which writes a trusted marker next to the storage state.
AUTH_COOKIES: dict[str, tuple[str, ...]] = {
    "linkedin": ("li_at",),
    "indeed": ("PPID", "SHOE", "SOCK"),
    "naukri": ("nauk_at", "is_login"),
    "glassdoor": ("GSESSIONID", "gdsid"),
    "wellfound": ("_wellfound_session",),
}


@dataclass(frozen=True, slots=True)
class SessionState:
    status: Literal["saved", "missing"]
    storage: str | None = None
    saved_at: str | None = None
    expires_at: str | None = None
    expired: bool = False
    logged_in: bool = False


def _iso_from_epoch(value: object) -> str | None:
    try:
        seconds = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if seconds <= 0:
        return None
    try:
        return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat(
            timespec="seconds"
        )
    except (OverflowError, OSError, ValueError):
        return None


def _iso_from_mtime(path: Path) -> str | None:
    try:
        return datetime.fromtimestamp(
            path.stat().st_mtime, tz=timezone.utc
        ).isoformat(timespec="seconds")
    except OSError:
        return None


def meta_path(settings: Settings, platform: str) -> Path:
    return settings.sessions_dir / f"{platform}.meta.json"


def _read_meta(settings: Settings, platform: str) -> dict[str, object] | None:
    path = meta_path(settings, platform)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _parse_storage(path: Path, platform: str) -> tuple[bool, str | None]:
    """Return ``(auth_cookie_found, expires_at)`` for a storage-state file."""

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, None
    if not isinstance(data, dict):
        return False, None
    cookies = data.get("cookies")
    if not isinstance(cookies, list):
        return False, None

    wanted = {name.casefold() for name in AUTH_COOKIES.get(platform, ())}
    if not wanted:
        return False, None
    expiry_values: list[float] = []
    found = False
    for cookie in cookies:
        if not isinstance(cookie, dict):
            continue
        name = str(cookie.get("name") or "").casefold()
        if name not in wanted or not cookie.get("value"):
            continue
        found = True
        try:
            expires = float(cookie.get("expires"))
        except (TypeError, ValueError):
            continue
        if expires > 0:
            expiry_values.append(expires)

    if not found:
        return False, None
    if not expiry_values:
        # Session cookies (expires = -1) are restored with the storage state,
        # but carry no expiry we can show.
        return True, None
    return True, _iso_from_epoch(min(expiry_values))


def _is_expired(expires_at: str | None) -> bool:
    if not expires_at:
        return False
    try:
        return datetime.fromisoformat(expires_at) <= datetime.now(timezone.utc)
    except ValueError:  # pragma: no cover - defensive
        return False


def session_state(settings: Settings, platform: str) -> SessionState:
    """Describe the saved session for a portal.

    The storage-state file written by the login flow is the canonical source.
    A sibling ``.meta.json`` marks a session that TalentLink saved on purpose
    (automatically or after the user pressed "Save session"); that marker lets
    us report "signed in" for portals whose auth cookie we do not know.
    Older profile directories remain a fallback.
    """

    state_file = settings.sessions_dir / f"{platform}.json"
    if state_file.is_file():
        cookie_found, expires_at = _parse_storage(state_file, platform)
        meta = _read_meta(settings, platform)
        saved_at = None
        if meta is not None:
            saved_at = str(meta.get("saved_at") or "") or None
        saved_at = saved_at or _iso_from_mtime(state_file)
        expired = _is_expired(expires_at)
        logged_in = bool(meta) or cookie_found
        if expired:
            logged_in = False
        return SessionState(
            status="saved",
            storage=str(state_file),
            saved_at=saved_at,
            expires_at=expires_at,
            expired=expired,
            logged_in=logged_in,
        )

    profile_dir = settings.profiles_dir / platform
    if profile_dir.is_dir() and any(profile_dir.iterdir()):
        return SessionState(
            status="saved",
            storage=str(profile_dir),
            saved_at=_iso_from_mtime(profile_dir),
            logged_in=False,
        )

    return SessionState(status="missing")


__all__ = ["AUTH_COOKIES", "SessionState", "meta_path", "session_state"]
