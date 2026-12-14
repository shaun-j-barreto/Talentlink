from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..schemas import AppSettings
from ..services.settings_store import (
    default_app_settings,
    load_app_settings,
    save_app_settings,
)

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=AppSettings)
async def get_settings(session: AsyncSession = Depends(get_session)) -> AppSettings:
    return await load_app_settings(session)


@router.put("", response_model=AppSettings)
async def put_settings(
    payload: AppSettings,
    session: AsyncSession = Depends(get_session),
) -> AppSettings:
    return await save_app_settings(session, payload)


@router.post("/reset", response_model=AppSettings)
async def reset_settings(
    session: AsyncSession = Depends(get_session),
) -> AppSettings:
    return await save_app_settings(session, default_app_settings())
