from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request

from ..platforms import PLATFORM_BY_ID, PLATFORM_INFOS
from ..schemas import SessionImportIn, SessionImportOut, SessionOut
from ..services.session_import import CookieImportError, import_session
from ..services.sessions import session_state

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _session_out(request: Request, platform: str) -> SessionOut:
    info = PLATFORM_BY_ID[platform]
    settings = request.app.state.settings
    logins = request.app.state.logins
    implemented = platform in request.app.state.adapters
    access: Literal["required", "optional", "none"] = "none"
    if not info.dev_only and info.login_url:
        access = "required" if info.requires_login else "optional"

    state = session_state(settings, platform)
    login_state, login_message = logins.state(platform)
    if login_state in ("idle", "saved"):
        login_state = "saved" if state.status == "saved" else "idle"
    return SessionOut(
        platform=info.id,
        label=info.label,
        status=state.status,
        requires_login=info.requires_login,
        storage=state.storage,
        login_state=login_state,  # type: ignore[arg-type]
        login_message=login_message,
        access=access,
        implemented=implemented,
        saved_at=state.saved_at,
        expires_at=state.expires_at,
        expired=state.expired,
        logged_in=state.logged_in,
    )


@router.get("", response_model=list[SessionOut])
async def list_sessions(request: Request) -> list[SessionOut]:
    return [
        _session_out(request, info.id)
        for info in PLATFORM_INFOS
        if not info.dev_only
    ]


@router.get("/{platform}/status", response_model=SessionOut)
async def session_status(platform: str, request: Request) -> SessionOut:
    if platform not in PLATFORM_BY_ID:
        raise HTTPException(status_code=404, detail="Unknown platform")
    return _session_out(request, platform)


@router.post("/{platform}/login")
async def start_login(
    platform: str, request: Request, force: bool = False
) -> dict[str, str]:
    info = PLATFORM_BY_ID.get(platform)
    if info is None:
        raise HTTPException(status_code=404, detail="Unknown platform")
    if info.dev_only:
        raise HTTPException(status_code=400, detail="The demo platform has no login")

    logins = request.app.state.logins
    settings = request.app.state.settings
    state = session_state(settings, platform)
    running, _ = logins.state(platform)
    if state.status == "saved" and not force and running != "running":
        return {
            "status": "saved",
            "message": f"{info.label} already has a saved session.",
        }
    result = logins.start(platform, info.login_url)
    if result == "running":
        return {
            "status": "running",
            "message": (
                "A browser window opened. Sign in there; the session saves "
                "automatically when the login cookie appears, or press "
                "\"Save session\" in TalentLink."
            ),
        }
    return {
        "status": result,
        "message": logins.state(platform)[1]
        or "Could not start the login.",
    }


@router.post("/{platform}/save")
async def save_session(platform: str, request: Request) -> dict[str, str]:
    """Save the session from an open login window.

    Some portals do not expose a cookie we can watch for. The user signs in,
    then presses this to store the current browser state.
    """

    info = PLATFORM_BY_ID.get(platform)
    if info is None:
        raise HTTPException(status_code=404, detail="Unknown platform")
    if info.dev_only:
        raise HTTPException(status_code=400, detail="The demo platform has no login")
    if not request.app.state.logins.request_save(platform):
        raise HTTPException(
            status_code=409,
            detail="No login window is open for this platform.",
        )
    return {
        "status": "saving",
        "message": "Saving the current browser session…",
    }


@router.post("/{platform}/import", response_model=SessionImportOut)
async def import_cookies(
    platform: str, payload: SessionImportIn, request: Request
) -> SessionImportOut:
    """Save a session exported from the user's normal browser."""

    info = PLATFORM_BY_ID.get(platform)
    if info is None:
        raise HTTPException(status_code=404, detail="Unknown platform")
    if info.dev_only:
        raise HTTPException(status_code=400, detail="The demo platform has no login")
    if not info.cookie_domains:
        raise HTTPException(
            status_code=400,
            detail=f"Session import is not available for {info.label}.",
        )
    running, _ = request.app.state.logins.state(platform)
    if running == "running":
        raise HTTPException(
            status_code=409,
            detail="Finish or cancel the open login window before importing.",
        )
    try:
        imported = import_session(
            request.app.state.settings,
            info,
            payload.raw,
            payload.browser,
        )
    except CookieImportError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    request.app.state.logins.reset_state(platform)
    return SessionImportOut(
        session=_session_out(request, platform), imported=imported
    )


@router.delete("/{platform}", status_code=204)
async def clear_session(platform: str, request: Request) -> None:
    if platform not in PLATFORM_BY_ID:
        raise HTTPException(status_code=404, detail="Unknown platform")
    request.app.state.logins.clear(platform)
