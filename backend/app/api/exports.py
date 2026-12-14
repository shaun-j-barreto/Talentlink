from __future__ import annotations

import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import Search
from ..services.job_query import JobFilters, jobs_statement, order_jobs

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
    format: Literal["csv"] = "csv",
    platform: str | None = None,
    status: str | None = None,
    min_score: float | None = Query(default=None, ge=0.0, le=1.0),
    session: AsyncSession = Depends(get_session),
) -> Response:
    search = await session.get(Search, search_id)
    if search is None:
        raise HTTPException(status_code=404, detail="Search not found")

    filters = JobFilters(platform=platform, status=status, min_score=min_score)
    statement = order_jobs(jobs_statement(search_id, filters), "newest").limit(5000)
    rows = (await session.execute(statement)).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "platform",
            "title",
            "company",
            "location",
            "salary",
            "employment_type",
            "experience",
            "remote",
            "posted_at",
            "posted_text",
            "apply_type",
            "match_score",
            "status",
            "canonical_url",
            "first_seen_at",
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
                _safe_cell(job.employment_type),
                _safe_cell(job.experience_text),
                "yes" if job.remote == 1 else ("no" if job.remote == 0 else ""),
                _safe_cell(job.posted_at),
                _safe_cell(job.posted_text),
                _safe_cell(job.apply_type),
                f"{result.match_score:.3f}" if result.match_score is not None else "",
                _safe_cell(state.status if state else "new"),
                _safe_cell(job.canonical_url),
                _safe_cell(job.first_seen_at),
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
