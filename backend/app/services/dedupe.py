from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Application, Job, JobSource, JobState, SearchResult
from .normalize import (
    group_key,
    normalize_company,
    normalize_location,
    normalize_title,
    tokens,
)


@dataclass(slots=True)
class DuplicateCandidate:
    job: Job
    similarity: float


def title_similarity(first: str | None, second: str | None) -> float:
    left = normalize_title(first)
    right = normalize_title(second)
    if not left or not right:
        return 0.0
    left_tokens = tokens(left)
    right_tokens = tokens(right)
    if left_tokens and right_tokens:
        jaccard = len(left_tokens & right_tokens) / len(left_tokens | right_tokens)
    else:
        jaccard = 0.0
    ratio = SequenceMatcher(None, left, right).ratio()
    return max(jaccard, ratio)


def locations_compatible(first: str | None, second: str | None) -> bool:
    """Unknown locations are permissive; known ones must share a token."""

    left = normalize_location(first)
    right = normalize_location(second)
    if not left or not right:
        return True
    return bool(set(left.split()) & set(right.split()))


def is_duplicate(
    job: Job,
    *,
    title: str,
    company: str | None,
    location: str | None,
    threshold: float = 0.82,
) -> tuple[bool, float]:
    if normalize_company(job.company) != normalize_company(company):
        return False, 0.0
    similarity = title_similarity(job.title, title)
    if similarity < threshold:
        return False, similarity
    if not locations_compatible(job.location, location):
        return False, similarity
    return True, similarity


async def find_duplicate(
    session: AsyncSession,
    *,
    platform: str,
    title: str,
    company: str | None,
    location: str | None,
    threshold: float = 0.82,
    limit: int = 60,
) -> DuplicateCandidate | None:
    company_norm = normalize_company(company)
    if not company_norm:
        return None

    candidates = (
        await session.scalars(
            select(Job)
            .where(
                Job.company_norm == company_norm,
                Job.merged_into_id.is_(None),
                # Cross-portal dedupe only. Same-portal reposts are left
                # alone so distinct postings with the same title survive.
                Job.platform != platform,
            )
            .order_by(Job.last_seen_at.desc())
            .limit(limit)
        )
    ).all()

    best: DuplicateCandidate | None = None
    for candidate in candidates:
        matched, similarity = is_duplicate(
            candidate,
            title=title,
            company=company,
            location=location,
            threshold=threshold,
        )
        if matched and (best is None or similarity > best.similarity):
            best = DuplicateCandidate(job=candidate, similarity=similarity)
    return best


async def attach_source(
    session: AsyncSession,
    *,
    job: Job,
    platform: str,
    external_id: str | None,
    source_url: str | None,
    canonical_url: str,
    seen_at: str,
) -> JobSource:
    """Record a platform copy of a logical job, reusing an existing row."""

    source: JobSource | None = None
    if external_id:
        source = await session.scalar(
            select(JobSource).where(
                JobSource.platform == platform,
                JobSource.external_id == external_id,
            )
        )
    if source is None:
        source = await session.scalar(
            select(JobSource).where(
                JobSource.job_id == job.id,
                JobSource.canonical_url == canonical_url,
            )
        )

    if source is None:
        source = JobSource(
            job_id=job.id,
            platform=platform,
            external_id=external_id,
            source_url=source_url,
            canonical_url=canonical_url,
            first_seen_at=seen_at,
            last_seen_at=seen_at,
        )
        session.add(source)
    else:
        source.job_id = job.id
        source.last_seen_at = seen_at
        if source_url:
            source.source_url = source_url
    await session.flush()
    return source


async def merge_jobs(
    session: AsyncSession, survivor: Job, duplicate: Job
) -> None:
    """Soft-merge ``duplicate`` into ``survivor`` and repoint references.

    The duplicate row is kept with ``merged_into_id`` set so the operation is
    reversible and no foreign keys break.
    """

    if survivor.id == duplicate.id or duplicate.merged_into_id is not None:
        return

    sources = (
        await session.scalars(
            select(JobSource).where(JobSource.job_id == duplicate.id)
        )
    ).all()
    for source in sources:
        existing = None
        if source.external_id:
            existing = await session.scalar(
                select(JobSource).where(
                    JobSource.platform == source.platform,
                    JobSource.external_id == source.external_id,
                    JobSource.id != source.id,
                )
            )
        if existing is not None:
            if source.last_seen_at > existing.last_seen_at:
                existing.last_seen_at = source.last_seen_at
            if source.source_url:
                existing.source_url = source.source_url
            await session.delete(source)
        else:
            source.job_id = survivor.id

    duplicate_results = (
        await session.scalars(
            select(SearchResult).where(SearchResult.job_id == duplicate.id)
        )
    ).all()
    for result in duplicate_results:
        existing_result = await session.get(
            SearchResult, (result.search_id, survivor.id)
        )
        if existing_result is None:
            session.add(
                SearchResult(
                    search_id=result.search_id,
                    job_id=survivor.id,
                    match_score=result.match_score,
                    matched_on=result.matched_on,
                    is_new=result.is_new,
                )
            )
        else:
            if (result.match_score or 0) > (existing_result.match_score or 0):
                existing_result.match_score = result.match_score
                existing_result.matched_on = result.matched_on
            existing_result.is_new = existing_result.is_new or result.is_new
        await session.delete(result)

    duplicate_state = await session.get(JobState, duplicate.id)
    if duplicate_state is not None:
        survivor_state = await session.get(JobState, survivor.id)
        if survivor_state is None:
            session.add(
                JobState(
                    job_id=survivor.id,
                    status=duplicate_state.status,
                    notes=duplicate_state.notes,
                    applied_at=duplicate_state.applied_at,
                    updated_at=duplicate_state.updated_at,
                )
            )
        else:
            if duplicate_state.notes:
                if survivor_state.notes:
                    if duplicate_state.notes not in survivor_state.notes:
                        survivor_state.notes = (
                            f"{survivor_state.notes}\n\n{duplicate_state.notes}"
                        )
                else:
                    survivor_state.notes = duplicate_state.notes
            if duplicate_state.applied_at and not survivor_state.applied_at:
                survivor_state.applied_at = duplicate_state.applied_at
        await session.delete(duplicate_state)

    duplicate_application = await session.scalar(
        select(Application).where(Application.source_job_id == duplicate.id)
    )
    if duplicate_application is not None:
        survivor_application = await session.scalar(
            select(Application).where(Application.source_job_id == survivor.id)
        )
        if survivor_application is None:
            duplicate_application.source_job_id = survivor.id

    if duplicate.first_seen_at < survivor.first_seen_at:
        survivor.first_seen_at = duplicate.first_seen_at
    if duplicate.last_seen_at > survivor.last_seen_at:
        survivor.last_seen_at = duplicate.last_seen_at
    if len(duplicate.description or "") > len(survivor.description or ""):
        survivor.description = duplicate.description
        survivor.description_html = duplicate.description_html
        survivor.jd_status = duplicate.jd_status
    if not survivor.salary and duplicate.salary:
        survivor.salary = duplicate.salary
    if not survivor.salary_min_lpa and duplicate.salary_min_lpa:
        survivor.salary_min_lpa = duplicate.salary_min_lpa
        survivor.salary_max_lpa = duplicate.salary_max_lpa
        survivor.salary_source = duplicate.salary_source
    if not survivor.experience_text and duplicate.experience_text:
        survivor.experience_text = duplicate.experience_text
    if survivor.experience_min is None and duplicate.experience_min is not None:
        survivor.experience_min = duplicate.experience_min
        survivor.experience_max = duplicate.experience_max
        survivor.experience_source = duplicate.experience_source
    if not survivor.location and duplicate.location:
        survivor.location = duplicate.location
        survivor.location_norm = duplicate.location_norm
    if not survivor.posted_at and duplicate.posted_at:
        survivor.posted_at = duplicate.posted_at
        survivor.posted_confidence = duplicate.posted_confidence
    if not survivor.skills_text and duplicate.skills_text:
        survivor.skills_text = duplicate.skills_text

    duplicate.merged_into_id = survivor.id
    await session.flush()


def logical_key(title: str, company: str | None, location: str | None) -> str:
    return group_key(title, company, location)


__all__ = [
    "DuplicateCandidate",
    "attach_source",
    "find_duplicate",
    "is_duplicate",
    "locations_compatible",
    "logical_key",
    "merge_jobs",
    "title_similarity",
]
