from __future__ import annotations

import hashlib
import re

from .locations import canonicalize_location

_NON_WORD = re.compile(r"[^a-z0-9+#.]+")
_LEGAL_TOKENS = {
    "co",
    "company",
    "corp",
    "corporation",
    "gmbh",
    "inc",
    "incorporated",
    "limited",
    "llc",
    "llp",
    "ltd",
    "plc",
    "private",
    "pvt",
}


def normalize_text(value: str | None) -> str:
    """Lowercase and collapse punctuation/whitespace for matching."""

    if not value:
        return ""
    lowered = str(value).casefold()
    lowered = _NON_WORD.sub(" ", lowered)
    return " ".join(lowered.split())


def normalize_title(value: str | None) -> str:
    return normalize_text(value)


def normalize_company(value: str | None) -> str:
    """Normalise a company name for grouping and filtering.

    Legal suffixes are removed only from the end so "Acme Systems Pvt. Ltd."
    and "Acme Systems" resolve to the same value. Meaningful words such as
    "technologies" or "solutions" are intentionally kept.
    """

    tokens = normalize_text(value).split()
    tokens = [token.rstrip(".") for token in tokens]
    while tokens and tokens[0] == "the":
        tokens.pop(0)
    while tokens and tokens[-1] in _LEGAL_TOKENS:
        tokens.pop()
    return " ".join(tokens)


def normalize_location(value: str | None) -> str:
    return canonicalize_location(value)


_JD_NON_WORD = re.compile(r"[^a-z0-9]+")


def jd_hash(description: str | None) -> str | None:
    if not description:
        return None
    text = _JD_NON_WORD.sub(" ", str(description).casefold())
    text = " ".join(text.split())
    if not text:
        return None
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def group_key(
    title: str | None, company: str | None, location: str | None
) -> str:
    key = "|".join(
        (
            normalize_company(company),
            normalize_title(title),
            normalize_location(location),
        )
    )
    return key[:256]


def tokens(value: str | None) -> set[str]:
    return {token for token in normalize_text(value).split() if len(token) > 1}


__all__ = [
    "group_key",
    "jd_hash",
    "normalize_company",
    "normalize_location",
    "normalize_text",
    "normalize_title",
    "tokens",
]
