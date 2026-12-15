from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models import Job, Search, SearchResult
from app.schemas import SearchParams
from app.services.job_query import JobFilters, jobs_statement


def iso(days_ago: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()


async def seed(sessionmaker):
    params = SearchParams(keywords=["devops"], platforms=["naukri"])
    async with sessionmaker() as session:
        search = Search(
            id="filter-test",
            params_json=params.model_dump_json(by_alias=True),
            status="done",
        )
        session.add(search)
        await session.flush()

        specs = [
            {
                "title": "Junior DevOps",
                "company": "Acme",
                "location": "Bengaluru",
                "experience_min": 2,
                "experience_max": 4,
                "salary_min_lpa": 6.0,
                "salary_max_lpa": 10.0,
                "work_mode": "onsite",
                "employment_type": "full-time",
                "description": "Junior role",
                "posted_at": iso(1),
                "is_new": True,
                "score": 0.9,
            },
            {
                "title": "Senior DevOps",
                "company": "Globex",
                "location": "Remote",
                "experience_min": 5,
                "experience_max": 8,
                "salary_min_lpa": 18.0,
                "salary_max_lpa": 25.0,
                "work_mode": "remote",
                "employment_type": "contract",
                "description": "Senior role",
                "posted_at": iso(4),
                "is_new": False,
                "score": 0.8,
            },
            {
                "title": "Platform Engineer",
                "company": "Initech",
                "location": "Hybrid - Pune",
                "experience_min": 10,
                "experience_max": None,
                "salary_min_lpa": None,
                "salary_max_lpa": None,
                "work_mode": "hybrid",
                "employment_type": None,
                "description": None,
                "posted_at": iso(20),
                "is_new": False,
                "score": 0.4,
            },
            {
                "title": "Unknown Level",
                "company": "Hooli",
                "location": None,
                "experience_min": None,
                "experience_max": None,
                "salary_min_lpa": None,
                "salary_max_lpa": None,
                "work_mode": "unknown",
                "employment_type": None,
                "description": "No dates or ranges",
                "posted_at": None,
                "is_new": False,
                "score": 0.2,
            },
        ]

        for index, spec in enumerate(specs, start=1):
            job = Job(
                platform="naukri",
                external_id=f"job-{index}",
                canonical_url=f"https://www.naukri.com/job-listings-test-{index}",
                title=spec["title"],
                company=spec["company"],
                location=spec["location"],
                experience_min=spec["experience_min"],
                experience_max=spec["experience_max"],
                salary_min_lpa=spec["salary_min_lpa"],
                salary_max_lpa=spec["salary_max_lpa"],
                work_mode=spec["work_mode"],
                employment_type=spec["employment_type"],
                description=spec["description"],
                posted_at=spec["posted_at"],
                first_seen_at=iso(1),
                last_seen_at=iso(1),
            )
            session.add(job)
            await session.flush()
            session.add(
                SearchResult(
                    search_id=search.id,
                    job_id=job.id,
                    match_score=spec["score"],
                    is_new=spec["is_new"],
                )
            )
        await session.commit()


async def titles(sessionmaker, filters: JobFilters) -> list[str]:
    async with sessionmaker() as session:
        rows = (
            await session.execute(
                jobs_statement("filter-test", filters).order_by(Job.id)
            )
        ).all()
    return [job.title for _result, job, _state in rows]


async def test_experience_overlap_and_unknown(sessionmaker):
    await seed(sessionmaker)

    assert await titles(
        sessionmaker,
        JobFilters(experience_min=4, experience_max=6),
    ) == ["Junior DevOps", "Senior DevOps"]

    assert await titles(
        sessionmaker,
        JobFilters(experience_min=4, experience_max=6, include_unknown=True),
    ) == ["Junior DevOps", "Senior DevOps", "Unknown Level"]

    assert await titles(
        sessionmaker,
        JobFilters(experience_min=9),
    ) == ["Platform Engineer"]


async def test_salary_overlap_and_unknown(sessionmaker):
    await seed(sessionmaker)

    assert await titles(
        sessionmaker,
        JobFilters(salary_min=10, salary_max=20),
    ) == ["Junior DevOps", "Senior DevOps"]

    assert await titles(
        sessionmaker,
        JobFilters(salary_min=10, salary_max=20, include_unknown=True),
    ) == ["Junior DevOps", "Senior DevOps", "Platform Engineer", "Unknown Level"]


async def test_work_mode_employment_and_posted(sessionmaker):
    await seed(sessionmaker)

    assert await titles(sessionmaker, JobFilters(work_mode="remote")) == [
        "Senior DevOps"
    ]
    assert await titles(sessionmaker, JobFilters(work_mode="unknown")) == [
        "Unknown Level"
    ]
    assert await titles(
        sessionmaker, JobFilters(employment_type="contract")
    ) == ["Senior DevOps"]
    assert await titles(
        sessionmaker,
        JobFilters(posted_after=iso(7)),
    ) == ["Junior DevOps", "Senior DevOps"]
    assert await titles(
        sessionmaker,
        JobFilters(posted_after=iso(7), include_unknown=True),
    ) == ["Junior DevOps", "Senior DevOps", "Unknown Level"]


async def test_text_score_jd_and_new_filters(sessionmaker):
    await seed(sessionmaker)

    assert await titles(sessionmaker, JobFilters(q="senior")) == ["Senior DevOps"]
    assert await titles(sessionmaker, JobFilters(company="globex")) == [
        "Senior DevOps"
    ]
    assert await titles(sessionmaker, JobFilters(location="pune")) == [
        "Platform Engineer"
    ]
    assert await titles(
        sessionmaker,
        JobFilters(locations=("bengaluru", "bangalore")),
    ) == ["Junior DevOps"]
    assert await titles(
        sessionmaker,
        JobFilters(locations=("pune", "navi mumbai")),
    ) == ["Platform Engineer"]
    assert await titles(sessionmaker, JobFilters(min_score=0.75)) == [
        "Junior DevOps",
        "Senior DevOps",
    ]
    assert await titles(sessionmaker, JobFilters(has_jd=True)) == [
        "Junior DevOps",
        "Senior DevOps",
        "Unknown Level",
    ]
    assert await titles(sessionmaker, JobFilters(has_jd=False)) == [
        "Platform Engineer"
    ]
    assert await titles(sessionmaker, JobFilters(new_only=True)) == [
        "Junior DevOps"
    ]
