from __future__ import annotations

from ..config import Settings


def session_storage(settings: Settings, platform: str) -> tuple[str, str | None]:
    profile_dir = settings.profiles_dir / platform
    cookie_file = settings.sessions_dir / f"{platform}.json"

    if profile_dir.is_dir() and any(profile_dir.iterdir()):
        return "saved", str(profile_dir)
    if cookie_file.is_file():
        return "saved", str(cookie_file)
    return "missing", None
