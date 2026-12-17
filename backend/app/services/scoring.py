from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from typing import Any
from zoneinfo import ZoneInfo

from ..schemas import ScoringWeights, SearchParams
from .dates import freshness, recency_label, within_recency
from .locations import matched_location
from .synonyms import synonym_variants

_NON_WORD = re.compile(r"[^a-z0-9+#.]+")


def normalize(text: str | None) -> str:
    if not text:
        return ""
    lowered = text.casefold()
    lowered = _NON_WORD.sub(" ", lowered)
    return " ".join(lowered.split())


def phrase_in(phrase: str | None, text: str | None) -> bool:
    haystack = normalize(text)
    if not haystack:
        return False
    for variant in synonym_variants(phrase):
        needle = normalize(variant)
        if needle and f" {needle} " in f" {haystack} ":
            return True
    return False


def any_phrase_in(phrases: list[str], text: str | None) -> list[str]:
    return [phrase for phrase in phrases if phrase_in(phrase, text)]


@dataclass(slots=True)
class Evaluation:
    passed: bool
    score: float
    matched_on: dict[str, Any] = field(default_factory=dict)
    failure: str | None = None
    code: str | None = None


def _title_component(keywords: list[str], title: str) -> tuple[float, list[str]]:
    title_norm = normalize(title)
    hits = [kw for kw in keywords if phrase_in(kw, title_norm)]
    if not keywords:
        return 0.0, []
    coverage = len(hits) / len(keywords)

    keyword_tokens = {
        token
        for keyword in keywords
        for token in normalize(keyword).split()
        if len(token) > 2
    }
    title_tokens = set(title_norm.split())
    token_overlap = (
        len(keyword_tokens & title_tokens) / len(keyword_tokens)
        if keyword_tokens
        else 0.0
    )

    fuzzy = 0.0
    for keyword in keywords:
        ratio = SequenceMatcher(None, normalize(keyword), title_norm).ratio()
        fuzzy = max(fuzzy, ratio)

    score = max(coverage, token_overlap * 0.9, fuzzy * 0.75 if fuzzy > 0.6 else 0.0)
    return min(score, 1.0), hits


def _skills_component(
    skills_any: list[str], skills_all: list[str], haystack: str
) -> tuple[float, list[str]]:
    if skills_all:
        found_all = any_phrase_in(skills_all, haystack)
        if len(found_all) < len(skills_all):
            return 0.0, found_all
        if not skills_any:
            return 1.0, found_all
    if skills_any:
        found = any_phrase_in(skills_any, haystack)
        return len(found) / len(skills_any), found
    return 0.0, []


def _location_component(
    requested: str | None, job_location: str | None, job_remote: int | None, remote: bool | None
) -> tuple[float, str | None]:
    if remote is True and job_remote == 1:
        return 1.0, "remote"
    if requested:
        if phrase_in(requested, job_location):
            return 1.0, requested
        if job_location is None or not job_location.strip():
            return 0.5, None
        return 0.0, None
    if job_remote == 1 and remote is not False:
        return 1.0, "remote"
    return 0.6, None


def evaluate_job(
    *,
    title: str,
    company: str | None,
    location: str | None,
    description: str | None,
    remote: int | None,
    posted_at: str | None,
    params: SearchParams,
    weights: ScoringWeights,
    now: datetime,
    tz: ZoneInfo,
) -> Evaluation:
    filters = params.filters
    title_norm = normalize(title)

    if filters.title_include and not any_phrase_in(filters.title_include, title):
        return Evaluation(
            False, 0.0, failure="title outside include list", code="title_include"
        )

    excluded_title = any_phrase_in(filters.title_exclude, title)
    if excluded_title:
        return Evaluation(
            False, 0.0, failure=f"excluded title: {excluded_title[0]}",
            code="title_exclude",
        )

    if filters.companies_include and not any_phrase_in(
        filters.companies_include, company
    ):
        return Evaluation(
            False, 0.0, failure="company outside include list",
            code="company_include",
        )

    excluded_company = any_phrase_in(filters.companies_exclude, company)
    if excluded_company:
        return Evaluation(
            False, 0.0, failure=f"excluded company: {excluded_company[0]}",
            code="company_exclude",
        )

    selected_location: str | None = None
    if params.locations:
        selected_location = matched_location(location, params.locations)
        if selected_location is None:
            return Evaluation(
                False,
                0.0,
                failure="location outside selected list",
                code="location",
            )

    if not within_recency(
        posted_at,
        params.recency,
        now=now,
        tz=tz,
        include_unknown=filters.include_unknown_dates,
    ):
        reason = "date outside recency window"
        code = "recency_window"
        if not posted_at:
            reason = "unknown posting date"
            code = "recency_unknown"
        return Evaluation(False, 0.0, failure=reason, code=code)

    haystack = " ".join(
        part for part in (title, company, location, description) if part
    )

    if filters.skills_all:
        missing = [
            skill for skill in filters.skills_all if not phrase_in(skill, haystack)
        ]
        if missing:
            return Evaluation(
                False, 0.0, failure=f"missing required skill: {missing[0]}",
                code="skills_all",
            )

    if filters.skills_any and not any_phrase_in(filters.skills_any, haystack):
        return Evaluation(
            False, 0.0, failure="none of the required skills found",
            code="skills_any",
        )

    title_score, title_hits = _title_component(params.keywords, title)
    skill_score, skill_hits = _skills_component(
        filters.skills_any, filters.skills_all, haystack
    )

    if not filters.skills_any and not filters.skills_all:
        keyword_tokens = {
            token
            for keyword in params.keywords
            for token in normalize(keyword).split()
            if len(token) > 2
        }
        haystack_tokens = set(normalize(haystack).split())
        if keyword_tokens:
            skill_score = len(keyword_tokens & haystack_tokens) / len(keyword_tokens)

    if selected_location is not None:
        location_score, location_hit = 1.0, selected_location
    else:
        location_score, location_hit = _location_component(
            params.location, location, remote, params.remote
        )
    fresh_score = freshness(posted_at, params.recency, now=now, tz=tz)

    total_weight = weights.title + weights.skills + weights.location + weights.recency
    score = (
        weights.title * title_score
        + weights.skills * skill_score
        + weights.location * location_score
        + weights.recency * fresh_score
    ) / total_weight
    score = round(max(0.0, min(1.0, score)), 3)

    if score < filters.min_score:
        return Evaluation(
            False,
            score,
            failure=f"score {score:.2f} below minimum {filters.min_score:.2f}",
            code="score",
        )

    reasons: list[str] = []
    if title_hits:
        reasons.append(f"title: {', '.join(title_hits[:3])}")
    if skill_hits:
        reasons.append(f"skills: {', '.join(skill_hits[:4])}")
    if filters.skills_any and not skill_hits:
        reasons.append("skills: partial")
    if location_hit:
        reasons.append(f"location: {location_hit}")
    if fresh_score > 0.6:
        reasons.append("fresh")
    if filters.title_include:
        reasons.append("title gate passed")

    return Evaluation(
        True,
        score,
        matched_on={
            "keywords": title_hits or params.keywords[:2],
            "skills": skill_hits,
            "title": title_hits,
            "location": location_hit,
            "fresh": fresh_score > 0.6,
            "reasons": reasons,
            "recency": recency_label(params.recency),
        },
    )


def score_only(*, title: str, keywords: list[str]) -> float:
    return _title_component(keywords, title)[0]
