from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import Application, Company, Job, JobSource, JobState, SearchResult
from ..schemas import JobDetail, JobPatch, JobStateOut
from ..services.applications import track_job
from ..services.liveness import check_job_liveness
from ..services.read_models import job_to_detail
from ..utils import utc_now_iso

router = APIRouter(prefix="/jobs", tags=["jobs"])


async def _detail(
    session: AsyncSession, job: Job, search_id: str | None
) -> JobDetail:
    state = await session.get(JobState, job.id)
    result = None
    if search_id:
        result = await session.get(SearchResult, (search_id, job.id))
    application = await session.scalar(
        select(Application.id).where(Application.source_job_id == job.id)
    )
    sources = (
        await session.scalars(
            select(JobSource)
            .where(JobSource.job_id == job.id)
            .order_by(JobSource.id)
        )
    ).all()
    company = (
        await session.get(Company, job.company_id)
        if job.company_id is not None
        else None
    )
    return job_to_detail(
        job,
        result,
        state,
        application_id=application,
        sources=list(sources),
        company=company,
    )


@router.get("/{job_id}", response_model=JobDetail)
async def get_job(
    job_id: int,
    search_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> JobDetail:
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return await _detail(session, job, search_id)


@router.post("/{job_id}/check-liveness", response_model=JobDetail)
async def check_liveness(
    job_id: int,
    search_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> JobDetail:
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    await check_job_liveness(job)
    await session.commit()
    await session.refresh(job)
    return await _detail(session, job, search_id)


@router.post("/{job_id}/fetch-jd", response_model=JobDetail)
async def fetch_jd(
    job_id: int,
    search_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> JobDetail:
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.description:
        return await _detail(session, job, search_id)
    raise HTTPException(
        status_code=409,
        detail=(
            "Full description is not available yet. Open the original posting "
            "on the portal."
        ),
    )


@router.patch("/{job_id}", response_model=JobStateOut)
async def patch_job(
    job_id: int,
    payload: JobPatch,
    session: AsyncSession = Depends(get_session),
) -> JobStateOut:
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    state = await session.get(JobState, job_id)
    if state is None:
        state = JobState(job_id=job_id, status="new", updated_at=utc_now_iso())

    changes = payload.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] is not None:
        state.status = changes["status"]
        if changes["status"] == "applied":
            state.applied_at = state.applied_at or utc_now_iso()
    if "notes" in changes:
        state.notes = changes["notes"]

    state.updated_at = utc_now_iso()
    session.add(state)

    if changes.get("status") == "applied":
        await track_job(session, job, applied_at=state.applied_at)

    await session.commit()
    await session.refresh(state)
    return JobStateOut(
        job_id=state.job_id,
        status=state.status,
        notes=state.notes,
        applied_at=state.applied_at,
        updated_at=state.updated_at,
    )
