from __future__ import annotations

from app.models import Job, Search, SearchResult
from app.schemas import SearchParams
from app.services.job_query import JobFilters, jobs_statement


async def _seed(sessionmaker) -> None:
    params = SearchParams(keywords=["devops"], platforms=["naukri"])
    async with sessionmaker() as session:
        session.add(
            Search(
                id="fts-test",
                params_json=params.model_dump_json(by_alias=True),
                status="done",
            )
        )
        await session.flush()
        specs = [
            ("Google Cloud Engineer", "Google", "Kubernetes and Terraform"),
            ("Java Developer", "Acme", "Spring and Java"),
            ("DevOps Engineer", "Globex", "AWS, Kubernetes"),
        ]
        for index, (title, company, description) in enumerate(specs, start=1):
            job = Job(
                platform="naukri",
                external_id=f"fts-{index}",
                canonical_url=f"https://example.test/jobs/{index}",
                title=title,
                company=company,
                description=description,
                first_seen_at="2026-12-14T00:00:00+00:00",
                last_seen_at="2026-12-14T00:00:00+00:00",
            )
            session.add(job)
            await session.flush()
            session.add(
                SearchResult(
                    search_id="fts-test",
                    job_id=job.id,
                    match_score=0.5,
                    is_new=True,
                )
            )
        await session.commit()


async def _titles(sessionmaker, filters: JobFilters) -> list[str]:
    async with sessionmaker() as session:
        rows = (
            await session.execute(
                jobs_statement("fts-test", filters).order_by(Job.id)
            )
        ).all()
    return [job.title for _result, job, _state in rows]


async def test_search_uses_tokens_not_substrings(sessionmaker):
    await _seed(sessionmaker)

    assert await _titles(sessionmaker, JobFilters(q="devops")) == [
        "DevOps Engineer"
    ]
    # "go" must not match "Google"; "java" must not match "Javascript".
    assert await _titles(sessionmaker, JobFilters(q="go")) == []
    assert await _titles(sessionmaker, JobFilters(q="java")) == [
        "Java Developer"
    ]
    assert await _titles(sessionmaker, JobFilters(q="kubernetes")) == [
        "Google Cloud Engineer",
        "DevOps Engineer",
    ]
    assert await _titles(sessionmaker, JobFilters(q="kubernetes terraform")) == [
        "Google Cloud Engineer"
    ]
    # Long tokens may prefix-match.
    assert await _titles(sessionmaker, JobFilters(q="terraf")) == [
        "Google Cloud Engineer"
    ]
    assert await _titles(sessionmaker, JobFilters(q="k8s")) == [
        "Google Cloud Engineer",
        "DevOps Engineer",
    ]
