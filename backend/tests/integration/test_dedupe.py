from __future__ import annotations

from sqlalchemy import select

from app.models import Application, Job, JobSource, JobState, Search, SearchResult
from app.schemas import SearchParams
from app.services.dedupe import find_duplicate, merge_jobs
from app.services.job_query import JobFilters, jobs_statement


async def _job(
    session,
    *,
    platform: str,
    external_id: str,
    title: str,
    company: str,
    location: str,
) -> Job:
    job = Job(
        platform=platform,
        external_id=external_id,
        canonical_url=f"https://{platform}.test/jobs/{external_id}",
        source_url=f"https://{platform}.test/jobs/{external_id}",
        title=title,
        title_norm=title.casefold(),
        company=company,
        company_norm=company.casefold(),
        location=location,
        location_norm=location.casefold(),
        first_seen_at="2026-12-14T00:00:00+00:00",
        last_seen_at="2026-12-14T00:00:00+00:00",
    )
    session.add(job)
    await session.flush()
    session.add(
        JobSource(
            job_id=job.id,
            platform=platform,
            external_id=external_id,
            source_url=job.source_url,
            canonical_url=job.canonical_url,
            first_seen_at=job.first_seen_at,
            last_seen_at=job.last_seen_at,
        )
    )
    await session.flush()
    return job


async def test_find_duplicate_only_across_platforms(sessionmaker):
    async with sessionmaker() as session:
        first = await _job(
            session,
            platform="naukri",
            external_id="n1",
            title="DevOps Engineer",
            company="Acme Systems",
            location="Bengaluru",
        )
        match = await find_duplicate(
            session,
            platform="linkedin",
            title="DevOps Engineer",
            company="Acme Systems Pvt. Ltd.",
            location="Bangalore",
        )
        assert match is not None
        assert match.job.id == first.id

        same_platform = await find_duplicate(
            session,
            platform="naukri",
            title="DevOps Engineer",
            company="Acme Systems",
            location="Bengaluru",
        )
        assert same_platform is None

        different_location = await find_duplicate(
            session,
            platform="linkedin",
            title="DevOps Engineer",
            company="Acme Systems",
            location="Pune",
        )
        assert different_location is None

        different_company = await find_duplicate(
            session,
            platform="linkedin",
            title="DevOps Engineer",
            company="Globex",
            location="Bengaluru",
        )
        assert different_company is None


async def test_merge_moves_sources_and_preserves_state(sessionmaker):
    params = SearchParams(keywords=["devops"], platforms=["naukri", "linkedin"])
    async with sessionmaker() as session:
        search = Search(
            id="merge-test",
            params_json=params.model_dump_json(by_alias=True),
            status="done",
        )
        session.add(search)
        await session.flush()

        survivor = await _job(
            session,
            platform="naukri",
            external_id="n1",
            title="DevOps Engineer",
            company="Acme Systems",
            location="Bengaluru",
        )
        duplicate = await _job(
            session,
            platform="linkedin",
            external_id="l1",
            title="DevOps Engineer",
            company="Acme Systems",
            location="Bangalore",
        )
        session.add_all(
            [
                SearchResult(
                    search_id=search.id,
                    job_id=survivor.id,
                    match_score=0.6,
                    is_new=False,
                ),
                SearchResult(
                    search_id=search.id,
                    job_id=duplicate.id,
                    match_score=0.9,
                    is_new=True,
                ),
            ]
        )
        session.add(
            JobState(
                job_id=duplicate.id,
                status="saved",
                notes="recruiter reached out",
                updated_at="2026-12-14T00:00:00+00:00",
            )
        )
        session.add(
            Application(
                source_job_id=duplicate.id,
                title="DevOps Engineer",
                company="Acme Systems",
                platform="linkedin",
                job_url="https://linkedin.test/jobs/l1",
                applied_at="2026-12-14",
            )
        )
        await session.commit()

        await merge_jobs(session, survivor, duplicate)
        await session.commit()

        refreshed_duplicate = await session.get(Job, duplicate.id)
        assert refreshed_duplicate is not None
        assert refreshed_duplicate.merged_into_id == survivor.id

        sources = (
            await session.scalars(
                select(JobSource).where(JobSource.job_id == survivor.id)
            )
        ).all()
        assert {source.platform for source in sources} == {"naukri", "linkedin"}

        results = (
            await session.scalars(
                select(SearchResult).where(SearchResult.job_id == survivor.id)
            )
        ).all()
        assert len(results) == 1
        assert results[0].match_score == 0.9
        assert results[0].is_new is True

        state = await session.get(JobState, survivor.id)
        assert state is not None
        assert state.status == "saved"
        assert state.notes == "recruiter reached out"

        application = await session.scalar(
            select(Application).where(Application.source_job_id == survivor.id)
        )
        assert application is not None

        # Platform filters use job_sources, so the merged LinkedIn copy still
        # makes the survivor match a LinkedIn-only filter.
        rows = (
            await session.execute(
                jobs_statement(
                    "merge-test", JobFilters(platforms=("linkedin",))
                )
            )
        ).all()
        assert len(rows) == 1
        assert rows[0][1].id == survivor.id
