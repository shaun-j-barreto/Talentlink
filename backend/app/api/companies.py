from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..models import Company, Job
from ..schemas import CompanyOut, CompanyPatch, CompanyRefreshIn
from ..services.company import company_signals, refresh_company

router = APIRouter(prefix="/companies", tags=["companies"])


def _company_out(company: Company, job_count: int) -> CompanyOut:
    return CompanyOut(
        id=company.id,
        name=company.name,
        name_norm=company.name_norm,
        domain=company.domain,
        website_url=company.website_url,
        careers_url=company.careers_url,
        linkedin_url=company.linkedin_url,
        ats_provider=company.ats_provider,
        employee_count=company.employee_count,
        founded_year=company.founded_year,
        funding_stage=company.funding_stage,
        total_raised_usd=company.total_raised_usd,
        hq_location=company.hq_location,
        cin=company.cin,
        gstin=company.gstin,
        ambitionbox_rating=company.ambitionbox_rating,
        ambitionbox_reviews=company.ambitionbox_reviews,
        glassdoor_rating=company.glassdoor_rating,
        glassdoor_reviews=company.glassdoor_reviews,
        confidence=company.confidence,
        risk_score=company.risk_score,
        signals=company_signals(company),
        user_verdict=company.user_verdict,
        notes=company.notes,
        last_checked_at=company.last_checked_at,
        job_count=job_count,
    )


async def _job_count(session: AsyncSession, company_id: int) -> int:
    return (
        await session.scalar(
            select(func.count())
            .select_from(Job)
            .where(
                Job.company_id == company_id,
                Job.merged_into_id.is_(None),
            )
        )
        or 0
    )


async def _load(session: AsyncSession, company_id: int) -> Company:
    company = await session.get(Company, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


@router.get("/{company_id}", response_model=CompanyOut)
async def get_company(
    company_id: int,
    session: AsyncSession = Depends(get_session),
) -> CompanyOut:
    company = await _load(session, company_id)
    return _company_out(company, await _job_count(session, company_id))


@router.post("/{company_id}/refresh", response_model=CompanyOut)
async def refresh(
    company_id: int,
    payload: CompanyRefreshIn,
    session: AsyncSession = Depends(get_session),
) -> CompanyOut:
    company = await _load(session, company_id)
    await refresh_company(session, company, checks=set(payload.checks))
    await session.commit()
    await session.refresh(company)
    return _company_out(company, await _job_count(session, company_id))


@router.patch("/{company_id}", response_model=CompanyOut)
async def patch_company(
    company_id: int,
    payload: CompanyPatch,
    session: AsyncSession = Depends(get_session),
) -> CompanyOut:
    company = await _load(session, company_id)
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        if key in {"user_verdict", "notes", "website_url", "careers_url",
                   "linkedin_url", "cin", "gstin"}:
            if key == "user_verdict" and value is None:
                value = "none"
            setattr(company, key, value)
    await session.commit()
    await session.refresh(company)
    return _company_out(company, await _job_count(session, company_id))
