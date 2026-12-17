from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Company, Job, JobSource
from ..utils import utc_now_iso
from .normalize import normalize_company

FREE_EMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "yahoo.co.in",
    "hotmail.com",
    "outlook.com",
    "live.com",
    "rediffmail.com",
    "protonmail.com",
}
_EMAIL_RE = re.compile(r"[\w.+-]+@([\w.-]+\.[a-z]{2,})", re.IGNORECASE)
_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120 Safari/537.36"
)


async def resolve_company(
    session: AsyncSession, name: str | None
) -> Company | None:
    normalized = normalize_company(name)
    if not normalized:
        return None
    company = await session.scalar(
        select(Company)
        .where(Company.name_norm == normalized)
        .order_by(Company.id)
        .limit(1)
    )
    if company is None:
        company = Company(
            name=(name or normalized).strip(),
            name_norm=normalized,
        )
        session.add(company)
        await session.flush()
    return company


def derive_domain_from_text(text: str | None) -> str | None:
    if not text:
        return None
    counts: dict[str, int] = {}
    for match in _EMAIL_RE.finditer(text):
        domain = match.group(1).casefold().strip(".")
        if domain in FREE_EMAIL_DOMAINS or domain.endswith(".local"):
            continue
        counts[domain] = counts.get(domain, 0) + 1
    if not counts:
        return None
    return max(counts, key=counts.get)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


async def _domain_signals(domain: str) -> dict[str, Any]:
    result: dict[str, Any] = {
        "domain": domain,
        "reachable": False,
        "https": False,
        "registered_at": None,
        "age_years": None,
    }
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=8.0,
            headers={"User-Agent": _USER_AGENT},
        ) as client:
            response = await client.get(f"https://{domain}")
        result["reachable"] = response.status_code < 500
        result["https"] = response.status_code < 500
    except httpx.HTTPError:
        pass

    try:
        async with httpx.AsyncClient(
            timeout=8.0, headers={"User-Agent": _USER_AGENT}
        ) as client:
            response = await client.get(f"https://rdap.org/domain/{domain}")
        if response.status_code == 200:
            payload = response.json()
            for event in payload.get("events") or []:
                if event.get("eventAction") == "registration":
                    registered = event.get("eventDate")
                    parsed = _parse_iso(registered)
                    if parsed is not None:
                        result["registered_at"] = parsed.date().isoformat()
                        age = (datetime.now(timezone.utc) - parsed).days / 365.25
                        result["age_years"] = round(age, 1)
                        break
    except (httpx.HTTPError, ValueError):
        pass
    return result


def _band(score: int, has_signals: bool) -> str:
    if not has_signals:
        return "unknown"
    if score >= 5:
        return "high"
    if score >= 2:
        return "medium"
    return "low"


async def refresh_company(
    session: AsyncSession,
    company: Company,
    *,
    checks: set[str] | None = None,
) -> Company:
    checks = checks or set()
    jobs = (
        await session.scalars(
            select(Job).where(
                Job.company_id == company.id,
                Job.merged_into_id.is_(None),
            )
        )
    ).all()
    job_ids = [job.id for job in jobs]
    sources = (
        await session.scalars(
            select(JobSource).where(JobSource.job_id.in_(job_ids))
        )
    ).all() if job_ids else []
    platforms = sorted({source.platform for source in sources} | {job.platform for job in jobs})
    descriptions = [job for job in jobs if job.description]
    high_risk = any(job.risk_level == "high" for job in jobs)
    agency = any(job.is_agency for job in jobs)
    domain = company.domain or derive_domain_from_text(
        "\n".join(job.description or "" for job in jobs[:20])
    )
    if domain:
        company.domain = domain

    signals: dict[str, Any] = {
        "job_count": len(jobs),
        "platforms": platforms,
        "description_count": len(descriptions),
        "high_risk": high_risk,
        "agency": agency,
    }
    reasons: list[str] = []
    score = 0

    if len(platforms) >= 2:
        score += 2
        reasons.append(f"listed on {len(platforms)} portals")
    if len(jobs) >= 5:
        score += 1
        reasons.append(f"{len(jobs)} listings seen")
    if jobs and len(descriptions) / len(jobs) >= 0.7:
        score += 1
        reasons.append("most listings include a description")
    if domain:
        score += 1
        reasons.append(f"corporate domain: {domain}")

    if "domain" in checks and domain:
        domain_info = await _domain_signals(domain)
        signals["domain"] = domain_info
        if domain_info.get("reachable"):
            score += 1
            reasons.append("website responds")
        age = domain_info.get("age_years")
        if isinstance(age, float):
            if age >= 2:
                score += 1
                reasons.append(f"domain age {age:.1f}y")
            elif age < 0.5:
                score -= 2
                reasons.append("domain registered less than 6 months ago")

    if agency:
        score -= 2
        reasons.append("staffing/consultancy name pattern")
    if high_risk:
        score -= 3
        reasons.append("high-risk content in a listing")
    if len(jobs) == 1:
        score -= 1
        reasons.append("only one listing seen")

    if company.user_verdict == "verified":
        score += 3
        reasons.append("marked verified by you")
    elif company.user_verdict == "blocked":
        score -= 5
        reasons.append("blocked by you")

    company.risk_score = float(score)
    company.confidence = _band(score, bool(jobs) or bool(domain))
    company.signals_json = json.dumps(
        {
            "score": score,
            "reasons": reasons,
            "signals": signals,
        },
        ensure_ascii=False,
    )
    company.last_checked_at = utc_now_iso()
    company.updated_at = utc_now_iso()
    await session.flush()
    return company


def company_signals(company: Company) -> dict[str, Any]:
    if not company.signals_json:
        return {}
    try:
        parsed = json.loads(company.signals_json)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


__all__ = [
    "FREE_EMAIL_DOMAINS",
    "company_signals",
    "derive_domain_from_text",
    "refresh_company",
    "resolve_company",
]
