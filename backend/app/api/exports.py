from __future__ import annotations

import csv
import io
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import Application, JobSource, Search
from ..services.applications import (
    ApplicationFilters,
    applications_statement,
    order_applications,
)
from ..services.dates import timezone_for
from ..services.job_query import jobs_statement, order_jobs
from ..utils import utcnow
from .job_filters import build_job_filters

router = APIRouter(prefix="/export", tags=["exports"])


def _safe_cell(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


@router.get("")
async def export_jobs(
    search_id: str,
    request: Request,
    format: Literal["csv"] = "csv",
    platform: str | None = None,
    platforms: list[str] | None = Query(default=None),
    status: str | None = None,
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
    session: AsyncSession = Depends(get_session),
) -> Response:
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
    statement = order_jobs(jobs_statement(search_id, filters), "newest").limit(5000)
    rows = (await session.execute(statement)).all()
    job_ids = [job.id for _result, job, _state in rows]
    source_rows = (
        await session.scalars(
            select(JobSource)
            .where(JobSource.job_id.in_(job_ids))
            .order_by(JobSource.id)
        )
    ).all() if job_ids else []
    source_platforms: dict[int, list[str]] = {}
    for source in source_rows:
        source_platforms.setdefault(source.job_id, []).append(source.platform)

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "platform",
            "title",
            "company",
            "location",
            "salary",
            "salary_min_lpa",
            "salary_max_lpa",
            "employment_type",
            "experience",
            "experience_min",
            "experience_max",
            "work_mode",
            "remote",
            "posted_at",
            "posted_text",
            "apply_type",
            "match_score",
            "status",
            "risk_level",
            "liveness_status",
            "source_platforms",
            "canonical_url",
            "first_seen_at",
            "last_seen_at",
        ]
    )
    for result, job, state in rows:
        writer.writerow(
            [
                _safe_cell(job.platform),
                _safe_cell(job.title),
                _safe_cell(job.company),
                _safe_cell(job.location),
                _safe_cell(job.salary),
                _safe_cell(job.salary_min_lpa),
                _safe_cell(job.salary_max_lpa),
                _safe_cell(job.employment_type),
                _safe_cell(job.experience_text),
                _safe_cell(job.experience_min),
                _safe_cell(job.experience_max),
                _safe_cell(job.work_mode),
                "yes" if job.remote == 1 else ("no" if job.remote == 0 else ""),
                _safe_cell(job.posted_at),
                _safe_cell(job.posted_text),
                _safe_cell(job.apply_type),
                f"{result.match_score:.3f}" if result.match_score is not None else "",
                _safe_cell(state.status if state else "new"),
                _safe_cell(job.risk_level or ""),
                _safe_cell(job.liveness_status or "unknown"),
                _safe_cell(", ".join(sorted(set(source_platforms.get(job.id, []))))),
                _safe_cell(job.canonical_url),
                _safe_cell(job.first_seen_at),
                _safe_cell(job.last_seen_at),
            ]
        )

    filename = f"talentlink-{search_id[:8]}.csv"
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/applications")
async def export_applications(
    q: str | None = None,
    stage: str | None = None,
    platform: str | None = None,
    applied_from: date | None = None,
    applied_to: date | None = None,
    follow_up_due: bool | None = None,
    sort: Literal["newest", "oldest", "company", "follow_up"] = "newest",
    session: AsyncSession = Depends(get_session),
) -> Response:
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
    statement = order_applications(
        applications_statement(filters, date.today()), sort
    ).limit(5000)
    rows = list(await session.scalars(statement))

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "platform",
            "title",
            "company",
            "location",
            "salary",
            "work_mode",
            "employment_type",
            "experience",
            "applied_at",
            "stage",
            "follow_up_at",
            "contact",
            "job_url",
            "notes",
            "jd_text",
        ]
    )
    for application in rows:
        writer.writerow(
            [
                _safe_cell(application.platform),
                _safe_cell(application.title),
                _safe_cell(application.company),
                _safe_cell(application.location),
                _safe_cell(application.salary),
                _safe_cell(application.work_mode),
                _safe_cell(application.employment_type),
                _safe_cell(application.experience_text),
                _safe_cell(application.applied_at),
                _safe_cell(application.stage),
                _safe_cell(application.follow_up_at),
                _safe_cell(application.contact),
                _safe_cell(application.job_url),
                _safe_cell(application.notes),
                _safe_cell(application.jd_text),
            ]
        )

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="talentlink-applications.csv"',
            "Cache-Control": "no-store",
        },
    )
