from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from ..platforms import PLATFORM_BY_ID, PLATFORM_INFOS
from ..schemas import SessionOut
from ..services.sessions import session_storage

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _session_out(request: Request, platform: str) -> SessionOut:
    info = PLATFORM_BY_ID[platform]
    settings = request.app.state.settings
    logins = request.app.state.logins
    status, storage = session_storage(settings, platform)
    login_state, login_message = logins.state(platform)
    if login_state in ("idle", "saved"):
        login_state = "saved" if status == "saved" else "idle"
    return SessionOut(
        platform=info.id,
        label=info.label,
        status=status,  # type: ignore[arg-type]
        requires_login=info.requires_login,
        storage=storage,
        login_state=login_state,  # type: ignore[arg-type]
        login_message=login_message,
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
    status, _storage = session_storage(settings, platform)
    running, _ = logins.state(platform)
    if status == "saved" and not force and running != "running":
        return {
            "status": "saved",
            "message": f"{info.label} already has a saved session.",
        }
    state = logins.start(platform, info.login_url)
    if state == "running":
        return {
            "status": "running",
            "message": (
                "A Firefox window opened. Sign in there; it closes "
                "automatically once the session is saved."
            ),
        }
    return {
        "status": state,
        "message": logins.state(platform)[1] or "Could not start the login.",
    }


@router.delete("/{platform}", status_code=204)
async def clear_session(platform: str, request: Request) -> None:
    if platform not in PLATFORM_BY_ID:
        raise HTTPException(status_code=404, detail="Unknown platform")
    request.app.state.logins.clear(platform)
