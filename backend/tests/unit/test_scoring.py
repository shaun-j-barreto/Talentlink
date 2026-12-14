from __future__ import annotations

from datetime import timedelta

from app.schemas import DaysRecency, ScoringWeights, SearchFilters, SearchParams
from app.services.dates import to_iso
from app.services.scoring import evaluate_job

WEIGHTS = ScoringWeights()


def _params(**overrides) -> SearchParams:
    base = {
        "keywords": ["devops"],
        "location": "India",
        "recency": DaysRecency(value=7),
        "platforms": ["fake"],
    }
    base.update(overrides)
    return SearchParams(**base)


def _evaluate(params, *, title="Senior DevOps Engineer", company="Acme Systems",
              location="Bengaluru, India", description="kubernetes terraform aws",
              remote=0, posted_days_ago=1, now=None, tz=None):
    return evaluate_job(
        title=title,
        company=company,
        location=location,
        description=description,
        remote=remote,
        posted_at=to_iso(now - timedelta(days=posted_days_ago)) if posted_days_ago is not None else None,
        params=params,
        weights=WEIGHTS,
        now=now,
        tz=tz,
    )


def test_relevant_job_passes(fixed_now, tz):
    result = _evaluate(_params(), now=fixed_now, tz=tz)
    assert result.passed
    assert result.score > 0.5
    assert "devops" in result.matched_on["keywords"]


def test_title_exclude_blocks(fixed_now, tz):
    params = _params(filters=SearchFilters(title_exclude=["frontend"]))
    result = _evaluate(
        params,
        title="Frontend Engineer",
        description="react typescript",
        now=fixed_now,
        tz=tz,
    )
    assert not result.passed
    assert "excluded title" in (result.failure or "")


def test_title_include_gate(fixed_now, tz):
    params = _params(filters=SearchFilters(title_include=["site reliability"]))
    result = _evaluate(params, now=fixed_now, tz=tz)
    assert not result.passed
    assert "include list" in (result.failure or "")


def test_company_exclude(fixed_now, tz):
    params = _params(filters=SearchFilters(companies_exclude=["Acme"]))
    result = _evaluate(params, now=fixed_now, tz=tz)
    assert not result.passed
    assert "excluded company" in (result.failure or "")


def test_skills_all_and_any(fixed_now, tz):
    ok = _evaluate(
        _params(filters=SearchFilters(skills_all=["kubernetes", "terraform"])),
        now=fixed_now,
        tz=tz,
    )
    assert ok.passed
    missing = _evaluate(
        _params(filters=SearchFilters(skills_all=["kubernetes", "golang"])),
        now=fixed_now,
        tz=tz,
    )
    assert not missing.passed
    none = _evaluate(
        _params(filters=SearchFilters(skills_any=["golang", "rust"])),
        now=fixed_now,
        tz=tz,
    )
    assert not none.passed


def test_recency_gate(fixed_now, tz):
    result = _evaluate(_params(), posted_days_ago=30, now=fixed_now, tz=tz)
    assert not result.passed
    assert "recency" in (result.failure or "")


def test_unknown_date_toggle(fixed_now, tz):
    strict = _evaluate(_params(), posted_days_ago=None, now=fixed_now, tz=tz)
    assert not strict.passed
    loose = _evaluate(
        _params(filters=SearchFilters(include_unknown_dates=True)),
        posted_days_ago=None,
        now=fixed_now,
        tz=tz,
    )
    assert loose.passed


def test_min_score(fixed_now, tz):
    result = _evaluate(
        _params(filters=SearchFilters(min_score=0.99)),
        now=fixed_now,
        tz=tz,
    )
    assert not result.passed
    assert "below minimum" in (result.failure or "")


def test_remote_location_boost(fixed_now, tz):
    result = _evaluate(
        _params(remote=True, location="India"),
        location="Remote (India)",
        remote=1,
        now=fixed_now,
        tz=tz,
    )
    assert result.passed
    assert result.matched_on["location"] == "remote"
