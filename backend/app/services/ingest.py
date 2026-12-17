from __future__ import annotations

import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Job, JobSource, Search, SearchResult
from ..schemas import ScoringWeights, SearchParams
from ..scrapers.base import IngestStats, RawJob
from ..utils import parse_iso, to_iso
from .attributes import (
    experience_overlaps,
    parse_employment_type,
    parse_experience,
    parse_salary,
    parse_work_mode,
)
from .canonical import canonicalize, dedupe_key
from .company import resolve_company
from .dates import parse_posted
from .dedupe import attach_source, find_duplicate
from .jd_extraction import extract_experience, extract_salary
from .liveness import looks_closed
from .normalize import (
    group_key,
    jd_hash,
    normalize_company,
    normalize_location,
    normalize_title,
)
from .risk import is_agency_company, merge_flags, risk_level, scan_jd
from .sanitize import ensure_html, plain_text
from .scoring import evaluate_job

logger = logging.getLogger(__name__)


def _skills_text(raw: RawJob) -> str | None:
    values: list[str] = []
    for key in ("skills", "tags"):
        item = raw.raw.get(key)
        if isinstance(item, str):
            values.append(item)
        elif isinstance(item, (list, tuple, set)):
            values.extend(str(entry) for entry in item if entry)
    cleaned: list[str] = []
    for value in values:
        for part in str(value).replace("|", ",").split(","):
            part = part.strip()
            if part and part not in cleaned:
                cleaned.append(part)
    return ", ".join(cleaned) or None


async def _existing_job(
    session: AsyncSession,
    *,
    platform: str,
    external_id: str | None,
    canonical: str,
    title: str,
    company: str | None,
    location: str | None,
) -> Job | None:
    job = await session.scalar(select(Job).where(Job.canonical_url == canonical))
    if job is None and external_id:
        source = await session.scalar(
            select(JobSource).where(
                JobSource.platform == platform,
                JobSource.external_id == external_id,
            )
        )
        if source is not None:
            job = await session.get(Job, source.job_id)
    if job is None and external_id:
        job = await session.scalar(
            select(Job).where(
                Job.platform == platform,
                Job.external_id == external_id,
            )
        )
    if job is None:
        duplicate = await find_duplicate(
            session,
            platform=platform,
            title=title,
            company=company,
            location=location,
        )
        if duplicate is not None:
            job = duplicate.job
            logger.debug(
                "merged %r at %s into job %s (similarity %.2f)",
                title,
                platform,
                job.id,
                duplicate.similarity,
            )
    while job is not None and job.merged_into_id is not None:
        job = await session.get(Job, job.merged_into_id)
    return job


def _drop(stats: IngestStats, reason: str) -> None:
    stats.diagnostics[reason] = stats.diagnostics.get(reason, 0) + 1


async def ingest_jobs(
    session: AsyncSession,
    *,
    search: Search,
    params: SearchParams,
    platform: str,
    raw_jobs: list[RawJob],
    weights: ScoringWeights,
    now: datetime,
    tz: ZoneInfo,
) -> IngestStats:
    stats = IngestStats()
    run_started = parse_iso(search.started_at) or now
    run_started_iso = to_iso(run_started)
    seen_now = to_iso(now)
    matched_ids: set[int] = set()

    for raw in raw_jobs:
        title = (raw.title or "").strip()
        source_url = (raw.source_url or "").strip()
        if not title or not source_url:
            stats.skipped += 1
            _drop(stats, "invalid")
            continue

        try:
            canonical, external_id = canonicalize(platform, source_url, raw.external_id)
        except (ValueError, KeyError):
            stats.skipped += 1
            _drop(stats, "invalid")
            continue
        if not canonical.startswith(("http://", "https://")):
            stats.skipped += 1
            _drop(stats, "invalid")
            continue

        posted_at: str | None = None
        confidence = "unknown"
        if raw.posted_at:
            posted_at, confidence = parse_posted(raw.posted_at, now=now, tz=tz)
        if not posted_at and raw.posted_text:
            posted_at, confidence = parse_posted(raw.posted_text, now=now, tz=tz)

        description = plain_text(raw.description)
        if not description and raw.description_html:
            description = plain_text(raw.description_html)
        description_html = ensure_html(description, raw.description_html)
        if description_html and not description:
            description = plain_text(description_html)

        apply_type = raw.apply_type if raw.apply_type in {"easy", "external"} else "unknown"

        experience_min, experience_max = parse_experience(raw.experience_text)
        experience_source = (
            "structured" if experience_min is not None else None
        )
        if experience_min is None and description:
            extracted_experience = extract_experience(description)
            if extracted_experience is not None:
                experience_min, experience_max = extracted_experience
                experience_source = "jd"

        salary_min_lpa, salary_max_lpa = parse_salary(raw.salary)
        salary_source = "structured" if salary_min_lpa is not None else None
        if salary_min_lpa is None and description:
            extracted_salary = extract_salary(description)
            if extracted_salary is not None:
                salary_min_lpa, salary_max_lpa = extracted_salary
                salary_source = "jd"

        work_mode = parse_work_mode(raw.location, raw.remote)
        employment_type = parse_employment_type(
            title, raw.employment_type, description
        )

        evaluation = evaluate_job(
            title=title,
            company=raw.company,
            location=raw.location,
            description=description,
            remote=raw.remote,
            posted_at=posted_at,
            params=params,
            weights=weights,
            now=now,
            tz=tz,
        )

        skills = _skills_text(raw)
        title_norm_v = normalize_title(title)
        company_norm_v = normalize_company(raw.company)
        location_norm_v = normalize_location(raw.location)
        group_key_v = group_key(title, raw.company, raw.location)
        hash_v = jd_hash(description)
        dedupe_v = dedupe_key(title, raw.company, raw.location)
        risk_flags = scan_jd(description)
        agency = is_agency_company(raw.company)
        if agency:
            risk_flags.append("agency")
        risk_flags_json = json.dumps(risk_flags, ensure_ascii=False)
        risk_level_v = risk_level(risk_flags)

        job = await _existing_job(
            session,
            platform=platform,
            external_id=external_id,
            canonical=canonical,
            title=title,
            company=raw.company,
            location=raw.location,
        )

        raw_json = json.dumps(raw.raw or {}, ensure_ascii=False, default=str)

        if job is None:
            job = Job(
                platform=platform,
                external_id=external_id,
                canonical_url=canonical,
                source_url=source_url,
                title=title,
                title_norm=title_norm_v,
                company=raw.company,
                company_norm=company_norm_v,
                location=raw.location,
                location_norm=location_norm_v,
                skills_text=skills,
                salary=raw.salary,
                employment_type=employment_type,
                experience_text=raw.experience_text,
                experience_min=experience_min,
                experience_max=experience_max,
                experience_source=experience_source,
                salary_min_lpa=salary_min_lpa,
                salary_max_lpa=salary_max_lpa,
                salary_source=salary_source,
                work_mode=work_mode,
                remote=raw.remote,
                posted_at=posted_at,
                posted_text=raw.posted_text,
                posted_confidence=confidence,
                description=description,
                description_html=description_html,
                jd_hash=hash_v,
                jd_status="ok" if description else "missing",
                apply_type=apply_type,
                dedupe_key=dedupe_v,
                group_key=group_key_v,
                risk_flags=risk_flags_json,
                risk_level=risk_level_v,
                is_agency=agency,
                liveness_status="closed" if looks_closed(description) else "unknown",
                first_seen_at=seen_now,
                last_seen_at=seen_now,
                raw_json=raw_json,
            )
            session.add(job)
            await session.flush()
        else:
            job.last_seen_at = seen_now
            if title:
                job.title = title
            job.title_norm = title_norm_v
            job.company_norm = company_norm_v
            job.location_norm = location_norm_v
            job.group_key = group_key_v
            job.dedupe_key = dedupe_v
            if hash_v:
                job.jd_hash = hash_v
            if skills:
                job.skills_text = skills
            try:
                existing_flags = json.loads(job.risk_flags or "[]")
            except ValueError:
                existing_flags = []
            if not isinstance(existing_flags, list):
                existing_flags = []
            merged_flags = merge_flags(existing_flags, risk_flags)
            job.risk_flags = json.dumps(merged_flags, ensure_ascii=False)
            job.risk_level = risk_level(merged_flags)
            job.is_agency = bool(job.is_agency or agency)
            if looks_closed(description):
                job.liveness_status = "closed"
            for field in ("company", "location", "salary", "experience_text"):
                value = getattr(raw, field)
                if value:
                    setattr(job, field, value)
            if employment_type:
                job.employment_type = employment_type
            existing_experience = job.experience_source == "structured" or (
                job.experience_source is None and job.experience_min is not None
            )
            if experience_min is not None and not (
                experience_source == "jd" and existing_experience
            ):
                job.experience_min = experience_min
                job.experience_max = experience_max
                job.experience_source = experience_source
            existing_salary = job.salary_source == "structured" or (
                job.salary_source is None and job.salary_min_lpa is not None
            )
            if salary_min_lpa is not None and not (
                salary_source == "jd" and existing_salary
            ):
                job.salary_min_lpa = salary_min_lpa
                job.salary_max_lpa = salary_max_lpa
                job.salary_source = salary_source
            if raw.remote is not None:
                job.remote = raw.remote
            job.work_mode = parse_work_mode(job.location, job.remote)
            if raw.posted_text:
                job.posted_text = raw.posted_text
            if posted_at and (
                not job.posted_at
                or (confidence == "exact" and job.posted_confidence != "exact")
            ):
                job.posted_at = posted_at
                job.posted_confidence = confidence
            if description and (
                not job.description or len(description) > len(job.description)
            ):
                job.description = description
                job.jd_status = "ok"
            if description_html and (
                not job.description_html
                or len(description_html) > len(job.description_html)
            ):
                job.description_html = description_html
            if raw.apply_type in {"easy", "external"}:
                job.apply_type = raw.apply_type
            if external_id and not job.external_id:
                job.external_id = external_id
            job.raw_json = raw_json

        company_profile = await resolve_company(session, raw.company)
        if company_profile is not None:
            job.company_id = company_profile.id

        await attach_source(
            session,
            job=job,
            platform=platform,
            external_id=external_id,
            source_url=source_url,
            canonical_url=canonical,
            seen_at=seen_now,
        )

        is_new = job.first_seen_at >= run_started_iso
        stats.scraped += 1

        if not experience_overlaps(
            params.experience_min,
            params.experience_max,
            experience_min,
            experience_max,
        ):
            _drop(stats, "experience")
            continue

        if not evaluation.passed:
            _drop(stats, evaluation.code or "other")
            continue

        matched_on = json.dumps(evaluation.matched_on, ensure_ascii=False)
        existing = await session.get(SearchResult, (search.id, job.id))
        if existing is None:
            session.add(
                SearchResult(
                    search_id=search.id,
                    job_id=job.id,
                    match_score=evaluation.score,
                    matched_on=matched_on,
                    is_new=is_new,
                )
            )
            await session.flush()
            if is_new:
                stats.new += 1
        else:
            existing.match_score = evaluation.score
            existing.matched_on = matched_on
            existing.is_new = existing.is_new or is_new
        if job.id not in matched_ids:
            matched_ids.add(job.id)
            stats.matched += 1

    stats.diagnostics["matched"] = stats.matched
    stats.diagnostics["new"] = stats.new
    return stats
