from __future__ import annotations

from app.models import Company, Job, JobSource
from app.services.company import (
    company_signals,
    derive_domain_from_text,
    refresh_company,
    resolve_company,
)


async def test_resolve_company_reuses_normalised_name(sessionmaker):
    async with sessionmaker() as session:
        first = await resolve_company(session, "Acme Systems Pvt. Ltd.")
        second = await resolve_company(session, "ACME SYSTEMS")
        await session.commit()

        assert first is not None and second is not None
        assert first.id == second.id
        assert first.name_norm == "acme systems"


def test_derive_domain_prefers_corporate_email():
    assert (
        derive_domain_from_text(
            "Contact hr@acme.com or jobs@acme.com. Gmail: acme@gmail.com"
        )
        == "acme.com"
    )
    assert derive_domain_from_text("Contact acme@gmail.com") is None


async def test_refresh_company_scores_local_signals(sessionmaker):
    async with sessionmaker() as session:
        company = await resolve_company(session, "Acme Systems")
        assert company is not None
        jobs = []
        for index, platform in enumerate(("naukri", "linkedin"), start=1):
            job = Job(
                platform=platform,
                external_id=f"c-{index}",
                canonical_url=f"https://{platform}.test/jobs/{index}",
                title="DevOps Engineer",
                company="Acme Systems",
                company_id=company.id,
                description="Kubernetes and AWS.",
                risk_level="none",
                first_seen_at="2026-12-14T00:00:00+00:00",
                last_seen_at="2026-12-14T00:00:00+00:00",
            )
            session.add(job)
            await session.flush()
            session.add(
                JobSource(
                    job_id=job.id,
                    platform=platform,
                    external_id=f"c-{index}",
                    canonical_url=job.canonical_url,
                    first_seen_at=job.first_seen_at,
                    last_seen_at=job.last_seen_at,
                )
            )
            jobs.append(job)
        await session.commit()

        await refresh_company(session, company)
        await session.commit()

        assert company.confidence == "medium"
        assert company.risk_score is not None and company.risk_score >= 2
        signals = company_signals(company)
        assert signals["signals"]["job_count"] == 2
        assert signals["signals"]["platforms"] == ["linkedin", "naukri"]
        assert any("portals" in reason for reason in signals["reasons"])


async def test_refresh_company_penalises_agency_and_high_risk(sessionmaker):
    async with sessionmaker() as session:
        company = await resolve_company(session, "Acme Staffing Solutions")
        assert company is not None
        session.add(
            Job(
                platform="naukri",
                external_id="risk-1",
                canonical_url="https://naukri.test/jobs/1",
                title="Data Entry",
                company="Acme Staffing Solutions",
                company_id=company.id,
                description="Pay a security deposit.",
                risk_level="high",
                is_agency=True,
                first_seen_at="2026-12-14T00:00:00+00:00",
                last_seen_at="2026-12-14T00:00:00+00:00",
            )
        )
        await session.commit()

        await refresh_company(session, company)
        await session.commit()

        assert company.confidence == "low"
        signals = company_signals(company)
        assert any("staffing" in reason for reason in signals["reasons"])
        assert any("high-risk" in reason for reason in signals["reasons"])


def test_company_signals_handles_invalid_json():
    company = Company(name="Acme", name_norm="acme", signals_json="{bad")
    assert company_signals(company) == {}
