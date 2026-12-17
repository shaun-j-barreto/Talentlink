from __future__ import annotations

from fastapi import APIRouter, Request

from ..platforms import PLATFORM_INFOS
from ..schemas import PlatformOut

router = APIRouter(prefix="/platforms", tags=["meta"])


@router.get("", response_model=list[PlatformOut])
async def list_platforms(request: Request) -> list[PlatformOut]:
    adapters = request.app.state.adapters
    return [
        PlatformOut(
            id=info.id,
            label=info.label,
            short=info.short,
            requires_login=info.requires_login,
            server_side_recency=info.server_side_recency,
            max_keywords=info.max_keywords,
            implemented=info.id in adapters,
            dev_only=info.dev_only,
            note=info.note,
        )
        for info in PLATFORM_INFOS
    ]
