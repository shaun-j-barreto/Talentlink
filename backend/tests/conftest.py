from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import pytest_asyncio

from app.config import Settings
from app.db import Base, create_engine, create_sessionmaker
from app.services.dates import timezone_for
from app.services.fts import create_fts_schema


@pytest.fixture
def tz() -> ZoneInfo:
    return timezone_for("Asia/Kolkata")


@pytest.fixture
def fixed_now(tz: ZoneInfo) -> datetime:
    return datetime(2026, 12, 14, 10, 0, tzinfo=tz)


@pytest_asyncio.fixture
async def test_engine(tmp_path):
    settings = Settings(data_dir=tmp_path / "data")
    engine = create_engine(settings)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await connection.run_sync(create_fts_schema)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def sessionmaker(test_engine):
    return create_sessionmaker(test_engine)
