from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import Application, Job, JobState
from ..schemas import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationSummary,
    ApplicationsPage,
    ApplicationUpdate,
)
from ..services.applications import (
    ApplicationFilters,
    application_out,
    application_summary,
    applications_statement,
    count_applications,
    create_application,
    delete_application,
    order_applications,
    track_job,
    update_application,
)
from ..utils import utc_now_iso

router = APIRouter(prefix="/applications", tags=["applications"])

Stage = Literal[
    "applied", "screening", "interview", "offer", "rejected", "withdrawn"
]
Sort = Literal["newest", "oldest", "company", "follow_up"]


@router.get("", response_model=ApplicationsPage)
async def list_applications(
    q: str | None = None,
    stage: Stage | None = None,
    platform: str | None = None,
    applied_from: date | None = None,
    applied_to: date | None = None,
    follow_up_due: bool | None = None,
    sort: Sort = "newest",
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> ApplicationsPage:
    if applied_from and applied_to and applied_to < applied_from:
        raise HTTPException(
            status_code=400,
            detail="The end date must be on or after the start date.",
        )
    filters = ApplicationFilters(
        q=q,
        stage=stage,
        platform=platform,
        applied_from=applied_from,
        applied_to=applied_to,
        follow_up_due=follow_up_due,
        sort=sort,
    )
    today = date.today()
    statement = order_applications(applications_statement(filters, today), sort)
    rows = list(
        await session.scalars(statement.offset(offset).limit(limit))
    )
    total = (
        await session.scalar(
            count_applications(applications_statement(filters, today))
        )
        or 0
    )
    return ApplicationsPage(
        items=[application_out(item) for item in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=ApplicationSummary)
async def summary(session: AsyncSession = Depends(get_session)) -> ApplicationSummary:
    values = await application_summary(session, date.today())
    return ApplicationSummary(**values)


@router.post("", response_model=ApplicationOut, status_code=201)
async def add_application(
    payload: ApplicationCreate,
    session: AsyncSession = Depends(get_session),
) -> ApplicationOut:
    try:
        application = await create_application(session, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return application_out(application)


@router.post("/from-job/{job_id}", response_model=ApplicationOut)
async def track_search_result(
    job_id: int,
    session: AsyncSession = Depends(get_session),
) -> ApplicationOut:
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    state = await session.get(JobState, job_id)
    if state is None:
        state = JobState(job_id=job_id, status="applied")
    state.status = "applied"
    state.applied_at = state.applied_at or utc_now_iso()
    state.updated_at = utc_now_iso()
    session.add(state)

    application = await track_job(session, job, applied_at=state.applied_at)
    await session.commit()
    await session.refresh(application)
    return application_out(application)


@router.get("/{application_id}", response_model=ApplicationOut)
async def get_application(
    application_id: int,
    session: AsyncSession = Depends(get_session),
) -> ApplicationOut:
    application = await session.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return application_out(application)


@router.patch("/{application_id}", response_model=ApplicationOut)
async def patch_application(
    application_id: int,
    payload: ApplicationUpdate,
    session: AsyncSession = Depends(get_session),
) -> ApplicationOut:
    application = await session.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    try:
        application = await update_application(session, application, payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return application_out(application)


@router.delete("/{application_id}", status_code=204)
async def remove_application(
    application_id: int,
    session: AsyncSession = Depends(get_session),
) -> None:
    application = await session.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found")
    await delete_application(session, application)
