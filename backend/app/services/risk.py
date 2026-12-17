from __future__ import annotations

import re

# Flags that indicate a likely scam rather than merely an imperfect listing.
HIGH_RISK = {
    "upfront_fee",
    "bank_details",
    "aadhaar_pan",
    "no_interview",
    "fake_offer",
}
MEDIUM_RISK = {
    "free_email",
    "url_shortener",
    "unrealistic_salary",
}
LOW_RISK = {
    "whatsapp_contact",
    "telegram_contact",
    "urgency",
}

_PATTERNS: dict[str, re.Pattern[str]] = {
    "upfront_fee": re.compile(
        r"(?:registration|security|refundable|training|processing|joining|"
        r"documentation|verification)\s+(?:fee|fees|deposit|charge|charges)"
        r"|(?:pay|deposit|transfer)\s+(?:a\s+)?(?:fee|deposit|amount)"
        r"|buy\s+(?:a\s+)?(?:kit|laptop|software)",
        re.IGNORECASE,
    ),
    "bank_details": re.compile(
        r"bank\s+account|account\s+number|ifsc\s*code|upi\s*(?:id|number)"
        r"|\bpaytm\b|\bgoogle\s*pay\b|\bphonepe\b",
        re.IGNORECASE,
    ),
    "aadhaar_pan": re.compile(
        r"\baadhaar\b|\baadhar\b|\bpan\s*(?:card|number)\b",
        re.IGNORECASE,
    ),
    "free_email": re.compile(
        r"[\w.+-]+@(?:gmail|yahoo|hotmail|outlook|rediffmail|protonmail|"
        r"ymail|live)\.(?:com|in|co\.in)",
        re.IGNORECASE,
    ),
    "url_shortener": re.compile(
        r"\b(?:bit\.ly|tinyurl\.com|t\.co|rb\.gy|forms\.gle|shorturl\.at|"
        r"cutt\.ly)\b",
        re.IGNORECASE,
    ),
    "whatsapp_contact": re.compile(r"\bwhatsapp\b|\bwa\.me\b", re.IGNORECASE),
    "telegram_contact": re.compile(r"\btelegram\b|\bt\.me\b", re.IGNORECASE),
    "no_interview": re.compile(
        r"\bno\s+interview\b|\bwithout\s+interview\b|\bdirect\s+joining\b",
        re.IGNORECASE,
    ),
    "urgency": re.compile(
        r"\blimited\s+seats?\b|\bonly\s+\d+\s+seats?\b|"
        r"\bimmediate\s+joining\b|\burgently\s+hiring\b",
        re.IGNORECASE,
    ),
    "fake_offer": re.compile(
        r"\bguaranteed\s+(?:job|placement|income)\b|"
        r"\bearn\s+(?:rs\.?\s*)?\d+\s*(?:k|thousand|lakh)\s+(?:daily|weekly)\b",
        re.IGNORECASE,
    ),
}

_AGENCY = re.compile(
    r"\b(?:staffing|recruitment|recruiter|manpower|placement|outsourcing|"
    r"consultancy|consulting|resourcing|executive\s+search|"
    r"hr\s+solutions|talent\s+solutions|hiring\s+solutions)\b",
    re.IGNORECASE,
)


def scan_jd(description: str | None) -> list[str]:
    if not description:
        return []
    flags: list[str] = []
    for flag, pattern in _PATTERNS.items():
        if pattern.search(description):
            flags.append(flag)
    return flags


def is_agency_company(name: str | None) -> bool:
    return bool(name and _AGENCY.search(name))


def risk_level(flags: list[str]) -> str:
    values = set(flags)
    if values & HIGH_RISK:
        return "high"
    if values & MEDIUM_RISK:
        return "medium"
    if values & LOW_RISK:
        return "low"
    return "none"


def merge_flags(*groups: list[str]) -> list[str]:
    merged: list[str] = []
    for group in groups:
        for flag in group:
            if flag not in merged:
                merged.append(flag)
    return merged


def ghost_score(
    *,
    repost_count: int = 1,
    company_job_count: int = 1,
    has_description: bool = True,
    age_days: float | None = None,
) -> float:
    """A small heuristic for likely ghost/stale postings.

    It is intentionally conservative: only repeated reposts, very large
    one-off posting bursts, missing descriptions, and old postings add up.
    """

    score = 0.0
    if repost_count > 3:
        score += min(0.5, 0.1 * (repost_count - 3))
    if company_job_count > 20:
        score += min(0.3, 0.01 * (company_job_count - 20))
    if not has_description:
        score += 0.2
    if age_days is not None and age_days > 45:
        score += min(0.3, (age_days - 45) / 300)
    return round(min(score, 1.0), 2)


__all__ = [
    "HIGH_RISK",
    "LOW_RISK",
    "MEDIUM_RISK",
    "ghost_score",
    "is_agency_company",
    "merge_flags",
    "risk_level",
    "scan_jd",
]
