from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from ..platforms import PLATFORM_BY_ID, PLATFORM_INFOS
from ..schemas import SessionOut
from ..services.sessions import session_storage

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=list[SessionOut])
async def list_sessions(request: Request) -> list[SessionOut]:
    settings = request.app.state.settings
    items: list[SessionOut] = []
    for info in PLATFORM_INFOS:
        if info.dev_only:
            continue
        status, storage = session_storage(settings, info.id)
        items.append(
            SessionOut(
                platform=info.id,
                label=info.label,
                status=status,  # type: ignore[arg-type]
                requires_login=info.requires_login,
                storage=storage,
            )
        )
    return items


@router.get("/{platform}/status", response_model=SessionOut)
async def session_status(platform: str, request: Request) -> SessionOut:
    info = PLATFORM_BY_ID.get(platform)
    if info is None:
        raise HTTPException(status_code=404, detail="Unknown platform")
    settings = request.app.state.settings
    status, storage = session_storage(settings, platform)
    return SessionOut(
        platform=info.id,
        label=info.label,
        status=status,  # type: ignore[arg-type]
        requires_login=info.requires_login,
        storage=storage,
    )


@router.post("/{platform}/login")
async def start_login(platform: str, request: Request) -> dict:
    info = PLATFORM_BY_ID.get(platform)
    if info is None:
        raise HTTPException(status_code=404, detail="Unknown platform")
    if info.dev_only:
        raise HTTPException(status_code=400, detail="The demo platform has no login")
    raise HTTPException(
        status_code=501,
        detail=(
            "The headed manual-login flow ships with the LinkedIn adapter "
            "(M4). Until then, only platforms that work without a session are "
            "available."
        ),
    )
