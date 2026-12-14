from __future__ import annotations

from fastapi import APIRouter, Request

from ..schemas import HealthOut

router = APIRouter(tags=["meta"])


@router.get("/health", response_model=HealthOut)
async def health(request: Request) -> HealthOut:
    settings = request.app.state.settings
    return HealthOut(
        status="ok",
        version=request.app.version,
        timezone=settings.timezone,
    )
