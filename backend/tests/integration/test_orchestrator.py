from __future__ import annotations

from sqlalchemy import select

from app.config import Settings
from app.models import PlatformRun, Search, SearchResult
from app.schemas import DaysRecency, SearchParams
from app.scrapers.fake import FakeAdapter
from app.services.broker import EventBroker
from app.services.orchestrator import RunManager


async def test_run_lifecycle_with_skipped_platform(sessionmaker, tmp_path):
    settings = Settings(
        data_dir=tmp_path / "data",
        demo_platform=True,
        max_platform_concurrency=2,
    )
    params = SearchParams(
        keywords=["devops"],
        location="India",
        recency=DaysRecency(value=7),
        platforms=["fake", "naukri"],
    )

    async with sessionmaker() as session:
        search = Search(
            id="run-test",
            params_json=params.model_dump_json(by_alias=True),
            status="queued",
        )
        session.add(search)
        await session.flush()
        session.add(
            PlatformRun(search_id="run-test", platform="fake", status="pending")
        )
        session.add(
            PlatformRun(search_id="run-test", platform="naukri", status="pending")
        )
        await session.commit()

    broker = EventBroker()
    queue = broker.subscribe("run-test")
    manager = RunManager(
        sessionmaker=sessionmaker,
        broker=broker,
        settings=settings,
        adapters={"fake": FakeAdapter(delay=0)},
    )

    manager.start("run-test")
    await manager.wait("run-test")

    events = []
    while not queue.empty():
        events.append(queue.get_nowait())
    kinds = {event["type"] for event in events}
    assert "run.started" in kinds
    assert "platform.started" in kinds
    assert "platform.done" in kinds
    assert "run.done" in kinds

    async with sessionmaker() as session:
        search = await session.get(Search, "run-test")
        assert search is not None
        assert search.status == "partial"
        assert search.finished_at is not None

        runs = {
            run.platform: run
            for run in await session.scalars(
                select(PlatformRun).where(PlatformRun.search_id == "run-test")
            )
        }
        assert runs["fake"].status == "ok"
        assert runs["fake"].jobs_matched > 0
        assert runs["naukri"].status == "skipped"
        assert runs["naukri"].error_class == "unavailable"

        result_count = await session.scalar(
            select(SearchResult).where(SearchResult.search_id == "run-test")
        )
        assert result_count is not None


async def test_aggregate_cancelled():
    from app.services.orchestrator import _aggregate

    assert _aggregate([], cancelled=True) == ("cancelled", "Cancelled by user.")
