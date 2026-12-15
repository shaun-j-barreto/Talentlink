from __future__ import annotations

import math
import re

# ---------------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------------

_EXP_RANGE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*(\d+(?:\.\d+)?)"
)
_EXP_PLUS = re.compile(r"(\d+(?:\.\d+)?)\s*\+")
_EXP_MIN_WORDS = re.compile(
    r"(?:at\s+least|min(?:imum)?|over)\s+(\d+(?:\.\d+)?)"
)
_EXP_YEARS = re.compile(r"(\d+(?:\.\d+)?)\s*(?:yrs?|years?)")

_EXP_UNKNOWN = {
    "",
    "any",
    "na",
    "n/a",
    "not disclosed",
    "not mentioned",
    "not specified",
    "unknown",
}


def parse_experience(value: str | None) -> tuple[int | None, int | None]:
    """Return (min_years, max_years) from a listing's experience text.

    ``max_years`` is ``None`` for open-ended ranges such as ``5+ years``.
    Both values are ``None`` when the source is missing or unparseable.
    """

    if not value:
        return None, None
    text = _normalise(value)
    if not text or text in _EXP_UNKNOWN:
        return None, None
    if any(
        token in text
        for token in ("fresher", "entry level", "graduate", "no experience")
    ):
        return 0, 0

    match = _EXP_RANGE.search(text)
    if match:
        low = _years(match.group(1))
        high = _years(match.group(2))
        if low is None or high is None:
            return None, None
        if low > high:
            low, high = high, low
        return low, high

    match = _EXP_PLUS.search(text)
    if match:
        low = _years(match.group(1))
        return (low, None) if low is not None else (None, None)

    match = _EXP_MIN_WORDS.search(text)
    if match:
        low = _years(match.group(1))
        return (low, None) if low is not None else (None, None)

    match = _EXP_YEARS.search(text)
    if match:
        low = _years(match.group(1))
        return (low, low) if low is not None else (None, None)

    return None, None


def experience_overlaps(
    requested_min: int | None,
    requested_max: int | None,
    job_min: int | None,
    job_max: int | None,
) -> bool:
    """Whether a job's experience range intersects the requested range."""

    if requested_min is None and requested_max is None:
        return True
    if job_min is None:
        # Unknown experience is kept at search time; the result filter can
        # hide it unless the user includes unknown values.
        return True
    high = job_max if job_max is not None else 10_000
    if requested_min is not None and high < requested_min:
        return False
    if requested_max is not None and job_min > requested_max:
        return False
    return True


def _years(raw: str) -> int | None:
    try:
        number = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0 or number > 60:
        return None
    return int(math.floor(number + 0.5))


# ---------------------------------------------------------------------------
# Salary
# ---------------------------------------------------------------------------

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_SALARY_UNKNOWN = (
    "not disclosed",
    "not listed",
    "not specified",
    "n/a",
    "na ",
    "negotiable",
    "as per",
    "hidden",
)


def parse_salary(value: str | None) -> tuple[float | None, float | None]:
    """Return (min_lpa, max_lpa) from a listing's salary text.

    Handles LPA/Lacs/Lakhs, absolute rupee amounts, crore, and monthly
    amounts. Returns ``(None, None)`` for undisclosed or unparseable values.
    """

    if not value:
        return None, None
    text = _normalise(value)
    if not text or any(token in text for token in _SALARY_UNKNOWN):
        return None, None
    # Indian digit grouping: 3,00,000 -> 300000.
    text = re.sub(r"(?<=\d),(?=\d)", "", text)

    numbers = [float(item) for item in _NUMBER_RE.findall(text)]
    numbers = [item for item in numbers if item >= 0]
    if not numbers:
        return None, None
    numbers = numbers[:2]

    monthly = bool(
        re.search(r"per\s*month|/\s*month|monthly|\bpm\b|\bp\.m\.?\b", text)
    ) or text.endswith("pm")

    if re.search(r"\bcr\b|crore", text):
        low, high = _range(numbers)
        factor = 1200.0 if monthly else 100.0
        return _clean_lpa(low * factor, high * factor)

    if re.search(r"\blpa\b|\blacs?\b|\blakhs?\b|\blakh\b", text):
        low, high = _range(numbers)
        factor = 12.0 if monthly else 1.0
        return _clean_lpa(low * factor, high * factor)

    if re.search(r"\bk\b|\bthousand\b", text):
        low, high = _range(numbers)
        factor = 0.12 if monthly else 0.01
        return _clean_lpa(low * factor, high * factor)

    low, high = _range(numbers)
    if monthly:
        if low > 1000:
            # Absolute monthly rupees, e.g. 50000-80000 per month.
            return _clean_lpa(low * 12 / 100_000, high * 12 / 100_000)
        # Shorthand such as 50-80k per month.
        return _clean_lpa(low * 0.12, high * 0.12)

    if high > 1000:
        # Absolute annual rupees, e.g. 3,00,000 - 5,00,000 P.A.
        return _clean_lpa(low / 100_000, high / 100_000)
    # Bare ranges are almost always LPA on job boards.
    return _clean_lpa(low, high)


def _range(numbers: list[float]) -> tuple[float, float]:
    if len(numbers) == 1:
        return numbers[0], numbers[0]
    low, high = numbers[0], numbers[1]
    return (low, high) if low <= high else (high, low)


def _clean_lpa(low: float, high: float) -> tuple[float | None, float | None]:
    if not (math.isfinite(low) and math.isfinite(high)):
        return None, None
    if low < 0 or high < 0:
        return None, None
    low = round(low, 1)
    high = round(high, 1)
    if low > high:
        low, high = high, low
    return low, high


# ---------------------------------------------------------------------------
# Work mode and employment type
# ---------------------------------------------------------------------------

_REMOTE_RE = re.compile(r"\bremote\b|work\s*from\s*home|\bwfh\b", re.IGNORECASE)
_HYBRID_RE = re.compile(r"\bhybrid\b", re.IGNORECASE)


def parse_work_mode(location: str | None, remote: int | None) -> str:
    if remote == 1:
        return "remote"
    text = (location or "").strip()
    if _REMOTE_RE.search(text):
        return "remote"
    if _HYBRID_RE.search(text):
        return "hybrid"
    if text:
        return "onsite"
    return "unknown"


def parse_employment_type(
    title: str | None,
    raw_type: str | None,
    description: str | None = None,
) -> str | None:
    explicit = _employment_type(raw_type)
    if explicit:
        return explicit
    explicit = _employment_type(title)
    if explicit:
        return explicit
    if description:
        return _employment_type(description[:500])
    return None


def _employment_type(value: str | None) -> str | None:
    if not value:
        return None
    text = _normalise(value)
    if "intern" in text:
        return "internship"
    if "part-time" in text or "part time" in text:
        return "part-time"
    if any(
        token in text
        for token in ("contract", "contractual", "freelance", "consultant")
    ):
        return "contract"
    if "full-time" in text or "full time" in text or "permanent" in text:
        return "full-time"
    return None


def _normalise(value: str) -> str:
    text = str(value).replace("\u00a0", " ").casefold()
    text = text.replace("–", "-").replace("—", "-").replace("−", "-")
    return " ".join(text.split())
