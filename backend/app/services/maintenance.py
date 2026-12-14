from __future__ import annotations

import logging

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..models import PlatformRun, Search
from ..utils import utc_now_iso

logger = logging.getLogger(__name__)


async def mark_interrupted_runs(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    """Fail runs that were active when the server stopped.

    Tasks live in memory, so anything left in queued/running is stale. Doing
    this on startup keeps the UI from showing a progress bar forever.
    """

    now = utc_now_iso()
    async with sessionmaker() as session:
        result = await session.execute(
            update(Search)
            .where(Search.status.in_(("queued", "running")))
            .values(
                status="failed",
                error="Server restarted before this run finished.",
                finished_at=now,
            )
        )
        await session.execute(
            update(PlatformRun)
            .where(PlatformRun.status.in_(("pending", "running")))
            .values(
                status="error",
                error="Server restarted before this platform finished.",
                error_class="interrupted",
                finished_at=now,
            )
        )
        await session.commit()
        if result.rowcount:
            logger.warning("marked %s interrupted search run(s) as failed", result.rowcount)
