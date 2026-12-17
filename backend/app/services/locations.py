from __future__ import annotations

import re
from collections.abc import Iterable

# Input aliases are intentionally generous for common Indian city/region names.
# Matching is token-based and case-insensitive, so a job listed as
# "Bengaluru, Karnataka" also matches an input of "Bangalore".
_ALIAS_GROUPS: dict[str, tuple[str, ...]] = {
    "bengaluru": ("bengaluru", "bangalore", "blr"),
    "mumbai": ("mumbai", "bombay", "navi mumbai", "thane"),
    "delhi": (
        "delhi",
        "new delhi",
        "delhi ncr",
        "ncr",
        "gurugram",
        "gurgaon",
        "noida",
        "greater noida",
        "ghaziabad",
        "faridabad",
    ),
    "hyderabad": ("hyderabad", "secunderabad"),
    "chennai": ("chennai", "madras"),
    "pune": ("pune", "pimpri", "chinchwad", "pimpri chinchwad"),
    "kolkata": ("kolkata", "calcutta"),
    "kochi": ("kochi", "cochin", "ernakulam"),
    "chandigarh": ("chandigarh", "mohali", "panchkula"),
    "ahmedabad": ("ahmedabad",),
    "jaipur": ("jaipur",),
    "indore": ("indore",),
    "nagpur": ("nagpur",),
    "lucknow": ("lucknow",),
    "coimbatore": ("coimbatore",),
    "goa": ("goa",),
}


def _normalise(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value.casefold()).split())


_LOOKUP: dict[str, tuple[str, ...]] = {}
for _canonical, _aliases in _ALIAS_GROUPS.items():
    _terms = tuple(_normalise(alias) for alias in _aliases)
    for _alias in _aliases:
        _LOOKUP[_normalise(_alias)] = _terms


_REMOTE_RE = re.compile(r"\bremote\b|work\s*from\s*home|\bwfh\b|\banywhere\b")

# Map every known alias to its canonical group key so stored locations compare
# consistently ("Bangalore", "Bengaluru" and "BLR" all become "bengaluru").
_CANONICAL_BY_ALIAS: dict[str, str] = {}
for _canonical, _aliases in _ALIAS_GROUPS.items():
    for _alias in _aliases:
        _CANONICAL_BY_ALIAS[_normalise(_alias)] = _canonical
_CANONICAL_BY_ALIAS["new delhi"] = "delhi"
_CANONICAL_BY_ALIAS["delhi ncr"] = "delhi"
_CANONICAL_BY_ALIAS["ncr"] = "delhi"


def canonicalize_location(value: str | None) -> str:
    """Return a stable, alias-expanded location string.

    Used for stored ``location_norm`` values and for local filtering. Remote
    listings collapse to ``remote``; empty/unknown values collapse to ``""``.
    """

    normalised = _normalise(value or "")
    if not normalised:
        return ""
    remote = bool(_REMOTE_RE.search(normalised))

    result = normalised
    # Longest aliases first so "navi mumbai" is replaced before "mumbai".
    for alias in sorted(_CANONICAL_BY_ALIAS, key=len, reverse=True):
        pattern = re.compile(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])")
        result = pattern.sub(_CANONICAL_BY_ALIAS[alias], result)

    tokens: list[str] = []
    if remote:
        tokens.append("remote")
    remote_words = {"remote", "work", "from", "home", "wfh", "anywhere"}
    for token in result.split():
        if remote and token in remote_words:
            continue
        if token not in tokens:
            tokens.append(token)
    return " ".join(tokens)


def split_locations(value: str | None) -> list[str]:
    if not value:
        return []
    return [
        part.strip()
        for part in re.split(r"[,;\n]", value)
        if part.strip()
    ]


def _inputs(values: Iterable[str] | str | None) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        return split_locations(values)
    parts: list[str] = []
    for value in values:
        parts.extend(split_locations(str(value)))
    return parts


def location_terms(values: Iterable[str] | str | None) -> tuple[str, ...]:
    """Expand city aliases into normalised match terms."""

    terms: list[str] = []
    seen: set[str] = set()
    for value in _inputs(values):
        key = _normalise(value)
        if not key:
            continue
        expanded = _LOOKUP.get(key) or (key,)
        for term in expanded:
            if term and term not in seen:
                seen.add(term)
                terms.append(term)
    return tuple(terms)


def _contains(haystack: str, needle: str) -> bool:
    return f" {needle} " in f" {haystack} "


def _haystack(value: str | None) -> str:
    return _normalise(value or "")


def matched_location(
    job_location: str | None, values: Iterable[str] | str | None
) -> str | None:
    """Return the first input label that matches the job location."""

    haystack = _haystack(job_location)
    if not haystack:
        return None
    for value in _inputs(values):
        key = _normalise(value)
        if not key:
            continue
        terms = _LOOKUP.get(key) or (key,)
        if any(_contains(haystack, term) for term in terms):
            return value
    return None


def matches_location(
    job_location: str | None, values: Iterable[str] | str | None
) -> bool:
    if not _inputs(values):
        return True
    return matched_location(job_location, values) is not None


__all__ = [
    "canonicalize_location",
    "location_terms",
    "matched_location",
    "matches_location",
    "split_locations",
]
