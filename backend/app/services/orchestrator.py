from __future__ import annotations

import asyncio
import json
import logging
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..config import Settings
from ..models import PlatformRun, Search
from ..schemas import ScoringWeights, SearchParams
from ..scrapers.errors import AdapterError, NeedsLogin
from ..scrapers.protocol import AdapterContext, PlatformAdapter
from ..utils import utc_now_iso, utcnow
from .broker import EventBroker
from .dates import timezone_for
from .ingest import ingest_jobs
from .read_models import build_search_out
from .settings_store import default_app_settings, load_app_settings

logger = logging.getLogger(__name__)

TERMINAL_SEARCH_STATUSES = {"done", "partial", "failed", "cancelled"}


class RunManager:
    def __init__(
        self,
        *,
        sessionmaker: async_sessionmaker[AsyncSession],
        broker: EventBroker,
        settings: Settings,
        adapters: dict[str, PlatformAdapter],
    ):
        self._sessionmaker = sessionmaker
        self._broker = broker
        self._settings = settings
        self._adapters = adapters
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._cancel: dict[str, asyncio.Event] = {}

    @property
    def broker(self) -> EventBroker:
        return self._broker

    def start(self, search_id: str) -> None:
        existing = self._tasks.get(search_id)
        if existing is not None and not existing.done():
            return
        cancel = asyncio.Event()
        self._cancel[search_id] = cancel
        task = asyncio.create_task(
            self._run(search_id, cancel), name=f"search-{search_id}"
        )
        self._tasks[search_id] = task
        task.add_done_callback(lambda _task: self._forget(search_id))

    def _forget(self, search_id: str) -> None:
        self._tasks.pop(search_id, None)
        self._cancel.pop(search_id, None)

    def cancel(self, search_id: str) -> bool:
        event = self._cancel.get(search_id)
        if event is None:
            return False
        event.set()
        return True

    async def wait(self, search_id: str) -> None:
        task = self._tasks.get(search_id)
        if task is not None:
            await task

    async def shutdown(self) -> None:
        for event in self._cancel.values():
            event.set()
        tasks = [task for task in self._tasks.values() if not task.done()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _run(self, search_id: str, cancel: asyncio.Event) -> None:
        tz = timezone_for(self._settings.timezone)
        try:
            async with self._sessionmaker() as session:
                search = await session.get(Search, search_id)
                if search is None:
                    return
                params = SearchParams.model_validate_json(search.params_json)
                app_settings = await load_app_settings(session)
                weights = app_settings.scoring
                search.status = "running"
                search.started_at = utc_now_iso()
                search.finished_at = None
                search.error = None
                await session.commit()
                runs = list(
                    await session.scalars(
                        select(PlatformRun)
                        .where(PlatformRun.search_id == search_id)
                        .order_by(PlatformRun.id)
                    )
                )

            self._broker.publish(
                search_id,
                {
                    "type": "run.started",
                    "search_id": search_id,
                    "platforms": [run.platform for run in runs],
                },
            )

            semaphore = asyncio.Semaphore(self._settings.max_platform_concurrency)
            tasks = [
                asyncio.create_task(
                    self._run_platform(
                        search_id=search_id,
                        run_id=run.id,
                        platform=run.platform,
                        params=params,
                        weights=weights,
                        cancel=cancel,
                        semaphore=semaphore,
                        tz=tz,
                    )
                )
                for run in runs
            ]
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

            async with self._sessionmaker() as session:
                search = await session.get(Search, search_id)
                if search is None:
                    return
                runs = list(
                    await session.scalars(
                        select(PlatformRun)
                        .where(PlatformRun.search_id == search_id)
                        .order_by(PlatformRun.id)
                    )
                )
                status, error = _aggregate(runs, cancel.is_set())
                search.status = status
                search.finished_at = utc_now_iso()
                search.error = error
                await session.commit()
                out = await build_search_out(session, search)

            self._broker.publish(
                search_id,
                {
                    "type": "run.done",
                    "search_id": search_id,
                    "status": status,
                    "error": error,
                    "counts": {run.platform: run.jobs_matched for run in runs},
                    "search": out.model_dump(mode="json", by_alias=True),
                },
            )
            logger.info(
                "search %s finished status=%s counts=%s",
                search_id,
                status,
                {run.platform: run.jobs_matched for run in runs},
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("search %s crashed", search_id)
            await self._mark_failed(search_id, f"{type(exc).__name__}: {exc}")

    async def _run_platform(
        self,
        *,
        search_id: str,
        run_id: int,
        platform: str,
        params: SearchParams,
        weights: ScoringWeights,
        cancel: asyncio.Event,
        semaphore: asyncio.Semaphore,
        tz: ZoneInfo,
    ) -> None:
        async with semaphore:
            if cancel.is_set():
                values = await self._finish_platform(
                    run_id,
                    status="cancelled",
                    error="Cancelled before this platform started.",
                    error_class="cancelled",
                )
                self._publish_platform_done(search_id, platform, values)
                return

            adapter = self._adapters.get(platform)
            if adapter is None:
                values = await self._finish_platform(
                    run_id,
                    status="skipped",
                    error="Adapter is not implemented in this build.",
                    error_class="unavailable",
                )
                self._publish_platform_done(search_id, platform, values)
                return

            await self._begin_platform(run_id)
            self._broker.publish(
                search_id,
                {"type": "platform.started", "platform": platform},
            )

            ctx = AdapterContext(self._settings, cancel)

            async def progress(pages: int, found: int) -> None:
                await self._record_progress(run_id, pages, found)
                self._broker.publish(
                    search_id,
                    {
                        "type": "platform.progress",
                        "platform": platform,
                        "pages": pages,
                        "jobs_found": found,
                    },
                )

            status = "ok"
            error: str | None = None
            error_class: str | None = None

            try:
                raw_jobs = await adapter.search(params, ctx, progress)
            except asyncio.CancelledError:
                async with self._sessionmaker() as session:
                    run = await session.get(PlatformRun, run_id)
                    if run is not None:
                        run.status = "cancelled"
                        run.error = "Cancelled."
                        run.error_class = "cancelled"
                        run.finished_at = utc_now_iso()
                        await session.commit()
                raise
            except AdapterError as exc:
                status = "needs_login" if isinstance(exc, NeedsLogin) else "error"
                error = str(exc) or type(exc).__name__
                error_class = exc.error_class
                logger.warning(
                    "search %s platform %s adapter error: %s",
                    search_id,
                    platform,
                    error,
                )
            except Exception as exc:  # pragma: no cover - defensive
                status = "error"
                error = f"{type(exc).__name__}: {exc}"
                error_class = "unexpected"
                logger.exception(
                    "search %s platform %s crashed", search_id, platform
                )

            if status == "ok":
                try:
                    async with self._sessionmaker() as session:
                        search = await session.get(Search, search_id)
                        run = await session.get(PlatformRun, run_id)
                        if search is None or run is None:
                            return
                        stats = await ingest_jobs(
                            session,
                            search=search,
                            params=params,
                            platform=platform,
                            raw_jobs=raw_jobs,
                            weights=weights,
                            now=utcnow(),
                            tz=tz,
                        )
                        run.jobs_found = stats.scraped
                        run.jobs_matched = stats.matched
                        diagnostics = dict(stats.diagnostics)
                        diagnostics.update(ctx.diagnostics)
                        run.diagnostics_json = json.dumps(
                            diagnostics, ensure_ascii=False, default=str
                        )
                        run.status = "ok"
                        run.error = None
                        run.error_class = None
                        run.finished_at = utc_now_iso()
                        await session.commit()
                    logger.info(
                        "search %s platform %s scraped=%d matched=%d new=%d",
                        search_id,
                        platform,
                        stats.scraped,
                        stats.matched,
                        stats.new,
                    )
                except asyncio.CancelledError:
                    raise
                except Exception as exc:  # pragma: no cover - defensive
                    status = "error"
                    error = f"Ingest failed: {type(exc).__name__}: {exc}"
                    error_class = "ingest_error"
                    logger.exception(
                        "search %s platform %s ingest failed",
                        search_id,
                        platform,
                    )
                    await self._finish_platform(
                        run_id,
                        status=status,
                        error=error,
                        error_class=error_class,
                    )
            else:
                await self._finish_platform(
                    run_id,
                    status=status,
                    error=error,
                    error_class=error_class,
                )

            values = await self._load_platform_values(run_id)
            self._publish_platform_done(search_id, platform, values)

    def _publish_platform_done(
        self, search_id: str, platform: str, values: dict[str, object]
    ) -> None:
        self._broker.publish(
            search_id,
            {
                "type": "platform.done",
                "platform": platform,
                "status": values.get("status"),
                "jobs_found": values.get("jobs_found", 0),
                "jobs_matched": values.get("jobs_matched", 0),
                "error": values.get("error"),
            },
        )

    async def _begin_platform(self, run_id: int) -> None:
        async with self._sessionmaker() as session:
            run = await session.get(PlatformRun, run_id)
            if run is None:
                return
            run.status = "running"
            run.started_at = utc_now_iso()
            await session.commit()

    async def _record_progress(self, run_id: int, pages: int, found: int) -> None:
        async with self._sessionmaker() as session:
            run = await session.get(PlatformRun, run_id)
            if run is None or run.status != "running":
                return
            run.pages_fetched = max(run.pages_fetched, pages)
            run.jobs_found = found
            await session.commit()

    async def _finish_platform(
        self,
        run_id: int,
        *,
        status: str,
        error: str | None = None,
        error_class: str | None = None,
    ) -> dict[str, object]:
        async with self._sessionmaker() as session:
            run = await session.get(PlatformRun, run_id)
            if run is None:
                return {"status": status, "error": error}
            run.status = status
            run.error = error
            run.error_class = error_class
            run.finished_at = utc_now_iso()
            await session.commit()
            return {
                "status": run.status,
                "jobs_found": run.jobs_found,
                "jobs_matched": run.jobs_matched,
                "pages_fetched": run.pages_fetched,
                "error": run.error,
            }

    async def _load_platform_values(self, run_id: int) -> dict[str, object]:
        async with self._sessionmaker() as session:
            run = await session.get(PlatformRun, run_id)
            if run is None:
                return {"status": "error", "error": "Run row missing"}
            return {
                "status": run.status,
                "jobs_found": run.jobs_found,
                "jobs_matched": run.jobs_matched,
                "pages_fetched": run.pages_fetched,
                "error": run.error,
            }

    async def _mark_failed(self, search_id: str, message: str) -> None:
        async with self._sessionmaker() as session:
            search = await session.get(Search, search_id)
            if search is None:
                return
            search.status = "failed"
            search.error = message
            search.finished_at = utc_now_iso()
            await session.commit()
            out = await build_search_out(session, search)
        self._broker.publish(
            search_id,
            {
                "type": "run.done",
                "search_id": search_id,
                "status": "failed",
                "error": message,
                "counts": {},
                "search": out.model_dump(mode="json", by_alias=True),
            },
        )


def _aggregate(runs: list[PlatformRun], cancelled: bool) -> tuple[str, str | None]:
    if cancelled:
        return "cancelled", "Cancelled by user."
    if not runs:
        return "failed", "No platforms were selected."
    statuses = [run.status for run in runs]
    if all(status == "ok" for status in statuses):
        return "done", None
    succeeded = sum(1 for status in statuses if status == "ok")
    failures = [
        run
        for run in runs
        if run.status in {"error", "needs_login", "cancelled", "skipped"}
    ]
    summary = "; ".join(
        f"{run.platform}: {run.error or run.status}" for run in failures[:4]
    )
    if succeeded:
        return "partial", summary or "Some platforms did not complete."
    if all(status == "skipped" for status in statuses):
        return "failed", "No usable platform adapters for this search."
    return "failed", summary or "All platforms failed."


def default_weights() -> ScoringWeights:
    return default_app_settings().scoring
