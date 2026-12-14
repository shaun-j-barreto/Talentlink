from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AppSetting
from ..schemas import (
    AppSettings,
    DaysRecency,
    DefaultsSettings,
    FilterDefaults,
    ScoringWeights,
)
from ..utils import utc_now_iso

SETTINGS_KEY = "app"


def default_app_settings() -> AppSettings:
    return AppSettings(
        defaults=DefaultsSettings(
            keywords=["platform engineer", "devops", "sre"],
            location="India",
            recency=DaysRecency(value=7),
            platforms=["naukri"],
            max_per_platform=100,
            jd_mode="lazy",
        ),
        filters=FilterDefaults(),
        scoring=ScoringWeights(),
    )


async def load_app_settings(session: AsyncSession) -> AppSettings:
    row = await session.get(AppSetting, SETTINGS_KEY)
    if row is None:
        return default_app_settings()
    try:
        return AppSettings.model_validate_json(row.value_json)
    except ValueError:
        return default_app_settings()


async def save_app_settings(
    session: AsyncSession, settings: AppSettings
) -> AppSettings:
    row = await session.get(AppSetting, SETTINGS_KEY)
    payload = settings.model_dump_json(by_alias=True)
    if row is None:
        session.add(
            AppSetting(
                key=SETTINGS_KEY,
                value_json=payload,
                updated_at=utc_now_iso(),
            )
        )
    else:
        row.value_json = payload
        row.updated_at = utc_now_iso()
    await session.commit()
    return settings


async def get_settings_row(session: AsyncSession) -> AppSetting | None:
    return await session.scalar(
        select(AppSetting).where(AppSetting.key == SETTINGS_KEY)
    )
