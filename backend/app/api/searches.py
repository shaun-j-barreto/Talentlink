from __future__ import annotations

import asyncio
import json
import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import Company, JobSource, PlatformRun, Search
from ..schemas import JobsPage, SearchCreated, SearchOut, SearchParams
from ..services.dates import timezone_for
from ..services.job_query import count_statement, jobs_statement, order_jobs
from ..services.read_models import build_search_out, job_to_summary
from ..utils import utcnow
from .job_filters import build_job_filters

router = APIRouter(prefix="/searches", tags=["searches"])

TERMINAL = {"done", "partial", "failed", "cancelled"}


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


@router.post("", response_model=SearchCreated, status_code=201)
async def create_search(
    payload: SearchParams,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> SearchCreated:
    search_id = str(uuid.uuid4())
    search = Search(
        id=search_id,
        params_json=payload.model_dump_json(by_alias=True),
        status="queued",
    )
    session.add(search)
    await session.flush()
    for platform in payload.platforms:
        session.add(
            PlatformRun(
                search_id=search_id,
                platform=platform,
                status="pending",
            )
        )
    await session.commit()
    request.app.state.runs.start(search_id)
    return SearchCreated(search_id=search_id, status="queued")


@router.get("", response_model=list[SearchOut])
async def list_searches(
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> list[SearchOut]:
    searches = list(
        await session.scalars(
            select(Search).order_by(Search.created_at.desc()).limit(limit)
        )
    )
    return [await build_search_out(session, search) for search in searches]


@router.get("/{search_id}", response_model=SearchOut)
async def get_search(
    search_id: str,
    session: AsyncSession = Depends(get_session),
) -> SearchOut:
    search = await session.get(Search, search_id)
    if search is None:
        raise HTTPException(status_code=404, detail="Search not found")
    return await build_search_out(session, search)


@router.post("/{search_id}/cancel")
async def cancel_search(search_id: str, request: Request) -> dict[str, bool]:
    sessionmaker = request.app.state.sessionmaker
    async with sessionmaker() as session:
        search = await session.get(Search, search_id)
        if search is None:
            raise HTTPException(status_code=404, detail="Search not found")
    accepted = request.app.state.runs.cancel(search_id)
    return {"cancelled": accepted}


@router.get("/{search_id}/events")
async def search_events(search_id: str, request: Request) -> StreamingResponse:
    sessionmaker = request.app.state.sessionmaker
    broker = request.app.state.broker

    queue = broker.subscribe(search_id)
    try:
        async with sessionmaker() as session:
            search = await session.get(Search, search_id)
            if search is None:
                raise HTTPException(status_code=404, detail="Search not found")
            out = await build_search_out(session, search)
    except Exception:
        broker.unsubscribe(search_id, queue)
        raise

    snapshot = out.model_dump(mode="json", by_alias=True)

    async def stream():
        finished = False
        try:
            yield _sse({"type": "snapshot", "search": snapshot})
            if out.status in TERMINAL:
                yield _sse(_done_event(out))
                return

            while not finished:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    yield ": ping\n\n"
                    status = await _read_status(sessionmaker, search_id)
                    if status in TERMINAL:
                        async with sessionmaker() as session:
                            search = await session.get(Search, search_id)
                            if search is not None:
                                current = await build_search_out(session, search)
                                yield _sse(_done_event(current))
                        finished = True
                    continue

                yield _sse(event)
                if event.get("type") == "run.done":
                    finished = True
        finally:
            broker.unsubscribe(search_id, queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/{search_id}/jobs", response_model=JobsPage)
async def list_jobs(
    search_id: str,
    request: Request,
    sort: Literal["newest", "relevance", "company"] = "newest",
    platform: str | None = None,
    platforms: list[str] | None = Query(default=None),
    status: Literal["new", "saved", "applied", "hidden", "rejected"] | None = None,
    statuses: list[str] | None = Query(default=None),
    min_score: float | None = Query(default=None, ge=0.0, le=1.0),
    company: str | None = None,
    company_exclude: list[str] | None = Query(default=None),
    company_match: Literal["contains", "exact"] = "contains",
    location: str | None = None,
    q: str | None = None,
    experience_min: int | None = Query(default=None, ge=0, le=60),
    experience_max: int | None = Query(default=None, ge=0, le=60),
    salary_min: float | None = Query(default=None, ge=0.0, le=1000.0),
    salary_max: float | None = Query(default=None, ge=0.0, le=1000.0),
    include_unknown: bool = False,
    include_unknown_experience: bool = False,
    include_unknown_salary: bool = False,
    include_unknown_dates: bool = False,
    include_unknown_location: bool = False,
    work_mode: Literal["remote", "hybrid", "onsite", "unknown"] | None = None,
    work_modes: list[str] | None = Query(default=None),
    employment_type: Literal[
        "full-time", "contract", "internship", "part-time", "unknown"
    ]
    | None = None,
    employment_types: list[str] | None = Query(default=None),
    has_jd: bool | None = None,
    jd_status: list[str] | None = Query(default=None),
    apply_type: list[str] | None = Query(default=None),
    posted_confidence: list[str] | None = Query(default=None),
    liveness: list[str] | None = Query(default=None),
    risk_level: list[str] | None = Query(default=None),
    company_confidence: list[str] | None = Query(default=None),
    hide_agencies: bool = False,
    new_only: bool = False,
    posted_within_hours: int | None = Query(default=None, ge=1, le=8760),
    posted_from: date | None = None,
    posted_to: date | None = None,
    seen_within_days: int | None = Query(default=None, ge=1, le=3650),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> JobsPage:
    search = await session.get(Search, search_id)
    if search is None:
        raise HTTPException(status_code=404, detail="Search not found")

    tz = timezone_for(request.app.state.settings.timezone)
    filters = build_job_filters(
        platform=platform,
        platforms=tuple(platforms or ()),
        status=status,
        statuses=tuple(statuses or ()),
        min_score=min_score,
        company=company,
        company_exclude=tuple(company_exclude or ()),
        company_match=company_match,
        location=location,
        q=q,
        experience_min=experience_min,
        experience_max=experience_max,
        salary_min=salary_min,
        salary_max=salary_max,
        include_unknown=include_unknown,
        include_unknown_experience=include_unknown_experience,
        include_unknown_salary=include_unknown_salary,
        include_unknown_dates=include_unknown_dates,
        include_unknown_location=include_unknown_location,
        work_mode=work_mode,
        work_modes=tuple(work_modes or ()),
        employment_type=employment_type,
        employment_types=tuple(employment_types or ()),
        has_jd=has_jd,
        jd_statuses=tuple(jd_status or ()),
        apply_types=tuple(apply_type or ()),
        posted_confidences=tuple(posted_confidence or ()),
        livenesses=tuple(liveness or ()),
        risk_levels=tuple(risk_level or ()),
        company_confidences=tuple(company_confidence or ()),
        hide_agencies=hide_agencies,
        new_only=new_only,
        posted_within_hours=posted_within_hours,
        posted_from=posted_from,
        posted_to=posted_to,
        seen_within_days=seen_within_days,
        tz=tz,
        now=utcnow(),
    )
    statement = order_jobs(jobs_statement(search_id, filters), sort)
    rows = (
        await session.execute(statement.offset(offset).limit(limit))
    ).all()
    total = (
        await session.scalar(count_statement(jobs_statement(search_id, filters)))
        or 0
    )
    sources = await _sources_for(
        session, [job.id for _result, job, _state in rows]
    )
    companies = await _companies_for(
        session, [job.company_id for _result, job, _state in rows if job.company_id]
    )
    items = [
        job_to_summary(
            job,
            result,
            state,
            sources=sources.get(job.id),
            company=companies.get(job.company_id) if job.company_id else None,
        )
        for result, job, state in rows
    ]
    return JobsPage(items=items, total=total, limit=limit, offset=offset)


async def _sources_for(
    session: AsyncSession, job_ids: list[int]
) -> dict[int, list[JobSource]]:
    if not job_ids:
        return {}
    sources = (
        await session.scalars(
            select(JobSource)
            .where(JobSource.job_id.in_(job_ids))
            .order_by(JobSource.id)
        )
    ).all()
    grouped: dict[int, list[JobSource]] = {}
    for source in sources:
        grouped.setdefault(source.job_id, []).append(source)
    return grouped


async def _companies_for(
    session: AsyncSession, company_ids: list[int]
) -> dict[int, Company]:
    if not company_ids:
        return {}
    rows = (
        await session.scalars(
            select(Company).where(Company.id.in_(set(company_ids)))
        )
    ).all()
    return {company.id: company for company in rows}


async def _read_status(sessionmaker, search_id: str) -> str | None:
    async with sessionmaker() as session:
        search = await session.get(Search, search_id)
        return search.status if search else None


def _done_event(out: SearchOut) -> dict:
    return {
        "type": "run.done",
        "search_id": out.id,
        "status": out.status,
        "error": out.error,
        "counts": {run.platform: run.jobs_matched for run in out.platforms},
        "search": out.model_dump(mode="json", by_alias=True),
    }
