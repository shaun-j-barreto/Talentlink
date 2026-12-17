from __future__ import annotations

import json
from datetime import timedelta

from sqlalchemy import func, select

from app.models import Job, Search, SearchResult
from app.schemas import DaysRecency, ScoringWeights, SearchParams
from app.scrapers.base import RawJob
from app.services.dates import to_iso
from app.services.ingest import ingest_jobs


def _params(**overrides) -> SearchParams:
    base = {
        "keywords": ["devops"],
        "location": "India",
        "recency": DaysRecency(value=7),
        "platforms": ["fake"],
    }
    base.update(overrides)
    return SearchParams(**base)


def _raw(
    index: int,
    *,
    age: str | None = "2 days ago",
    title: str = "DevOps Engineer",
    location: str = "Bengaluru, India",
) -> RawJob:
    return RawJob(
        platform="fake",
        external_id=f"job-{index}",
        title=title,
        company="Acme Systems",
        location=location,
        source_url=f"https://demo.local/jobs/{title.lower().replace(' ', '-')}-{index}?utm_source=x",
        posted_text=age,
        description="Kubernetes and terraform on AWS.",
        description_html="<p>Kubernetes and terraform on AWS.</p>",
        experience_text="3-8 Yrs",
        salary="₹18–25 LPA",
        employment_type="Full-time",
        apply_type="external",
    )


async def _search(session, params: SearchParams, started_at: str, search_id: str = "search-1") -> Search:
    search = Search(
        id=search_id,
        params_json=params.model_dump_json(by_alias=True),
        status="running",
        started_at=started_at,
    )
    session.add(search)
    await session.flush()
    return search


async def test_ingest_filters_and_stores(sessionmaker, fixed_now, tz):
    params = _params()
    raw_jobs = [
        _raw(1, age="2 days ago"),
        _raw(2, age="30 days ago"),
        _raw(3, age=None),
    ]
    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now))
        stats = await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=raw_jobs,
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()

        assert stats.scraped == 3
        assert stats.matched == 1
        assert stats.skipped == 0
        assert stats.diagnostics["matched"] == 1
        assert stats.diagnostics["recency_window"] == 1
        assert stats.diagnostics["recency_unknown"] == 1
        assert await session.scalar(select(func.count()).select_from(Job)) == 3
        assert (
            await session.scalar(select(func.count()).select_from(SearchResult))
            == 1
        )
        job = await session.scalar(
            select(Job).where(Job.external_id == "job-1")
        )
        assert job is not None
        assert job.posted_confidence == "relative"
        assert job.jd_status == "ok"
        assert job.experience_min == 3
        assert job.experience_max == 8
        assert job.experience_source == "structured"
        assert job.salary_min_lpa == 18.0
        assert job.salary_max_lpa == 25.0
        assert job.salary_source == "structured"
        assert job.work_mode == "onsite"
        assert job.employment_type == "full-time"
        assert job.risk_level == "none"
        assert job.is_agency is False
        result = await session.scalar(select(SearchResult))
        assert result is not None
        assert result.is_new is True
        assert result.match_score and result.match_score > 0


async def test_ingest_extracts_missing_ranges_from_description(
    sessionmaker, fixed_now, tz
):
    params = _params(experience_min=2, experience_max=4)
    raw = RawJob(
        platform="fake",
        external_id="jd-1",
        title="Site Reliability Engineer",
        company="Acme Systems",
        location="Bengaluru, India",
        source_url="https://demo.local/jobs/sre-jd-1",
        posted_text="2 days ago",
        description=(
            "Requirements:\n"
            "3-5 years of experience with Kubernetes\n"
            "Salary: 12-18 LPA\n"
            "Terraform on AWS."
        ),
        apply_type="external",
    )
    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now), "search-jd")
        stats = await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=[raw],
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()

        assert stats.matched == 1
        job = await session.scalar(select(Job).where(Job.external_id == "jd-1"))
        assert job is not None
        assert (job.experience_min, job.experience_max) == (3, 5)
        assert job.experience_source == "jd"
        assert (job.salary_min_lpa, job.salary_max_lpa) == (12.0, 18.0)
        assert job.salary_source == "jd"


async def test_structured_ranges_win_over_description(
    sessionmaker, fixed_now, tz
):
    params = _params()
    raw = RawJob(
        platform="fake",
        external_id="jd-2",
        title="DevOps Engineer",
        company="Acme Systems",
        location="Bengaluru, India",
        source_url="https://demo.local/jobs/devops-jd-2",
        posted_text="2 days ago",
        description="Experience: 10-12 years\nSalary: 30-40 LPA",
        experience_text="3-8 Yrs",
        salary="₹18–25 LPA",
        apply_type="external",
    )
    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now), "search-structured")
        await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=[raw],
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()

        job = await session.scalar(select(Job).where(Job.external_id == "jd-2"))
        assert job is not None
        assert (job.experience_min, job.experience_max) == (3, 8)
        assert job.experience_source == "structured"
        assert (job.salary_min_lpa, job.salary_max_lpa) == (18.0, 25.0)
        assert job.salary_source == "structured"


async def test_multiple_locations_are_filtered_at_ingest(
    sessionmaker, fixed_now, tz
):
    params = _params(locations=["Bangalore", "Delhi"])
    raw_jobs = [
        _raw(1, location="Bengaluru, Karnataka"),
        _raw(2, location="New Delhi"),
        _raw(3, location="Mumbai, Maharashtra"),
    ]
    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now), "search-locations")
        stats = await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=raw_jobs,
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()

        assert stats.scraped == 3
        assert stats.matched == 2
        locations = (
            await session.scalars(
                select(Job.location)
                .join(SearchResult, SearchResult.job_id == Job.id)
                .where(SearchResult.search_id == "search-locations")
            )
        ).all()
        assert set(locations) == {"Bengaluru, Karnataka", "New Delhi"}


async def test_search_experience_range_skips_non_overlapping_jobs(
    sessionmaker, fixed_now, tz
):
    params = _params(experience_min=10, experience_max=20)
    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now))
        stats = await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=[_raw(1)],
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()
        assert stats.scraped == 1
        assert stats.matched == 0
        assert await session.scalar(select(func.count()).select_from(Job)) == 1
        assert (
            await session.scalar(select(func.count()).select_from(SearchResult))
            == 0
        )


async def test_ingest_dedupes_same_url(sessionmaker, fixed_now, tz):
    params = _params()
    first = _raw(1)
    second = _raw(1, title="DevOps Engineer")
    second.source_url = first.source_url

    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now))
        stats = await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=[first, second],
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()
        assert stats.scraped == 2
        assert stats.matched == 1
        assert await session.scalar(select(func.count()).select_from(Job)) == 1
        assert (
            await session.scalar(select(func.count()).select_from(SearchResult))
            == 1
        )


async def test_cross_run_result_is_not_new(sessionmaker, fixed_now, tz):
    params = _params()
    raw = _raw(1)

    async with sessionmaker() as session:
        first_search = await _search(
            session, params, to_iso(fixed_now), search_id="search-1"
        )
        await ingest_jobs(
            session,
            search=first_search,
            params=params,
            platform="fake",
            raw_jobs=[raw],
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()

    later = fixed_now + timedelta(hours=1)
    async with sessionmaker() as session:
        second_search = await _search(
            session, params, to_iso(later), search_id="search-2"
        )
        stats = await ingest_jobs(
            session,
            search=second_search,
            params=params,
            platform="fake",
            raw_jobs=[raw],
            weights=ScoringWeights(),
            now=later,
            tz=tz,
        )
        await session.commit()
        assert stats.new == 0
        result = await session.scalar(
            select(SearchResult).where(SearchResult.search_id == "search-2")
        )
        assert result is not None
        assert result.is_new is False


async def test_html_is_sanitized(sessionmaker, fixed_now, tz):
    params = _params()
    raw = _raw(1)
    raw.description_html = (
        '<p onclick="alert(1)">Hello<script>alert(1)</script>'
        '<a href="javascript:alert(1)">bad</a></p>'
    )
    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now))
        await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=[raw],
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()
        job = await session.scalar(select(Job))
        assert job is not None
        assert job.description_html is not None
        assert "<script" not in job.description_html
        assert "onclick" not in job.description_html
        assert "javascript:" not in job.description_html


async def test_matched_on_has_reasons(sessionmaker, fixed_now, tz):
    params = _params()
    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now))
        await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=[_raw(1)],
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()
        result = await session.scalar(select(SearchResult))
        assert result is not None
        payload = json.loads(result.matched_on or "{}")
        assert payload["keywords"]
        assert payload["reasons"]


async def test_risk_flags_and_agency_are_stored(sessionmaker, fixed_now, tz):
    params = _params()
    raw = _raw(1, title="Data Entry Operator")
    raw.company = "Acme Staffing Solutions"
    raw.description = (
        "Pay a refundable security deposit. Send your Aadhaar and contact "
        "hr.acme@gmail.com on WhatsApp."
    )
    async with sessionmaker() as session:
        search = await _search(session, params, to_iso(fixed_now))
        await ingest_jobs(
            session,
            search=search,
            params=params,
            platform="fake",
            raw_jobs=[raw],
            weights=ScoringWeights(),
            now=fixed_now,
            tz=tz,
        )
        await session.commit()
        job = await session.scalar(select(Job))
        assert job is not None
        assert job.risk_level == "high"
        assert job.is_agency is True
        flags = json.loads(job.risk_flags or "[]")
        assert "upfront_fee" in flags
        assert "agency" in flags
