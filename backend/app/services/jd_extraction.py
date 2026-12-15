from __future__ import annotations

import re

# Common separators and units in Indian job descriptions.
_SEP = r"(?:-|–|—|to)"
_YEARS = r"(?:years?|yrs?)"
_EXP_NUMBER = r"\d{1,2}(?:\.\d+)?"
_SAL_NUMBER = r"\d{1,3}(?:\.\d+)?"
_MONEY = r"(?:\d{1,3}(?:,\d{2,3})+|\d{4,9})"
_CURRENCY = r"(?:₹|rs\.?|inr)?"

_EXP_RANGE = re.compile(
    rf"(?<![\d.])({_EXP_NUMBER})\s*{_SEP}\s*({_EXP_NUMBER})\s*\+?\s*{_YEARS}\b",
    re.IGNORECASE,
)
_EXP_PLUS = re.compile(
    rf"(?<![\d.])({_EXP_NUMBER})\s*\+\s*{_YEARS}\b", re.IGNORECASE
)
_EXP_MIN = re.compile(
    rf"\b(?:minimum|min\.?|at\s+least|more\s+than|over)\s*(?:of\s*)?"
    rf"({_EXP_NUMBER})\s*\+?\s*{_YEARS}\b",
    re.IGNORECASE,
)
_EXP_SINGLE = re.compile(
    rf"(?<![\d.])({_EXP_NUMBER})\s*{_YEARS}\b", re.IGNORECASE
)
_EXP_FRESHER = re.compile(
    rf"\b(freshers?|entry[- ]level|no\s+(?:prior\s+)?experience|"
    rf"0\s*{_SEP}\s*0\s*{_YEARS})\b",
    re.IGNORECASE,
)

_EXP_CONTEXT = re.compile(
    r"\b(experience|exp|minimum|min|at\s+least|required|requirements?|"
    r"candidate|you\s+have|qualifications?|eligibility|freshers?|entry[- ]level|"
    r"must\s+have)\b",
    re.IGNORECASE,
)
_EXP_NEGATIVE = re.compile(
    r"\b(founded|established|in\s+business|serving|anniversary|years?\s+old|"
    r"team\s+of|employees|notice\s+period|probation|contract\s+duration|"
    r"project\s+duration)\b",
    re.IGNORECASE,
)

_SAL_RANGE_UNIT = re.compile(
    rf"(?<![\d.])({_SAL_NUMBER})\s*{_SEP}\s*{_CURRENCY}\s*"
    rf"({_SAL_NUMBER})\s*(lpa|lakhs?|lacs?|crores?|cr)\b",
    re.IGNORECASE,
)
_SAL_RANGE_TOTAL = re.compile(
    rf"{_CURRENCY}\s*({_MONEY})\s*{_SEP}\s*{_CURRENCY}\s*({_MONEY})\s*"
    rf"(per\s+annum|p\.?\s?a\.?|annually|per\s+month|/\s*month|monthly|pm)\b",
    re.IGNORECASE,
)
_SAL_SINGLE_UNIT = re.compile(
    rf"(?<![\d.])(?P<qualifier>up\s*to|upto|from|starting\s*at|minimum|"
    rf"maximum|max|around|approx\.?)?\s*{_CURRENCY}\s*"
    rf"({_SAL_NUMBER})\s*(lpa|lakhs?|lacs?|crores?|cr)\b",
    re.IGNORECASE,
)
_SAL_SINGLE_TOTAL = re.compile(
    rf"{_CURRENCY}\s*({_MONEY})\s*"
    rf"(per\s+annum|p\.?\s?a\.?|annually|per\s+month|/\s*month|monthly|pm)\b",
    re.IGNORECASE,
)
_SAL_RANGE_K = re.compile(
    rf"(?<![\d.]){_CURRENCY}\s*(\d{{1,3}})\s*k\s*{_SEP}\s*"
    rf"{_CURRENCY}\s*(\d{{1,3}})\s*k?\s*"
    rf"(per\s+month|/\s*month|monthly|pm)\b",
    re.IGNORECASE,
)
_SAL_SINGLE_K = re.compile(
    rf"(?<![\d.]){_CURRENCY}\s*(\d{{1,3}})\s*k\s*"
    rf"(per\s+month|/\s*month|monthly|pm)\b",
    re.IGNORECASE,
)

_SAL_CONTEXT = re.compile(
    r"\b(salary|compensation|ctc|package|pay|remuneration|stipend|"
    r"per\s+annum|per\s+month|monthly|annually|lpa|lakhs?|lacs?)\b",
    re.IGNORECASE,
)
_SAL_NEGATIVE = re.compile(
    r"\b(budget|revenue|turnover|funding|valuation|project\s+cost|"
    r"client\s+billing|pricing|fee)\b",
    re.IGNORECASE,
)
_HEADING_RE = re.compile(r"^[a-z][a-z /&-]{1,45}$")


def _clean(text: str | None) -> str:
    if not text:
        return ""
    value = (
        text.replace("\u00a0", " ")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2212", "-")
    )
    return re.sub(r"[ \t]+", " ", value)


def _line(text: str, start: int) -> str:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    if line_end == -1:
        line_end = len(text)
    return text[line_start:line_end].casefold()


def _heading(text: str, start: int) -> str:
    lines = text[:start].splitlines()
    for line in reversed(lines[-4:]):
        cleaned = line.strip().rstrip(":").casefold()
        if not cleaned:
            continue
        if any(
            word in cleaned
            for word in (
                "experience",
                "requirement",
                "qualification",
                "eligibility",
                "what you'll bring",
                "what you will bring",
                "what we're looking for",
                "what we are looking for",
                "you'll need",
                "you will need",
                "must have",
                "ideal candidate",
                "desired skills",
                "skills",
            )
        ):
            return "experience"
        if any(
            word in cleaned
            for word in ("salary", "compensation", "ctc", "package", "pay")
        ):
            return "salary"
        if cleaned in {"desired skills", "about you"}:
            return "experience"
        if _HEADING_RE.fullmatch(cleaned):
            return ""
    return ""


def _experience_context(text: str, start: int) -> bool:
    line = _line(text, start)
    near = text[max(0, start - 45) : start + 45].casefold()
    if _EXP_NEGATIVE.search(line) and not _EXP_CONTEXT.search(near):
        return False
    if _EXP_CONTEXT.search(near):
        return True
    return _heading(text, start) == "experience"


def _number(raw: str) -> float | None:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if not (0 <= value <= 60):
        return None
    return value


def _years(raw: str) -> int | None:
    value = _number(raw)
    return None if value is None else int(round(value))


def extract_experience(text: str | None) -> tuple[int, int | None] | None:
    """Extract a total-experience range from a job description.

    Only matches with real experience context are accepted; company history,
    team size, notice periods, and contract durations are ignored.
    """

    clean = _clean(text)
    if not clean:
        return None

    for pattern in (_EXP_RANGE, _EXP_PLUS, _EXP_MIN, _EXP_SINGLE):
        for match in pattern.finditer(clean):
            if not _experience_context(clean, match.start()):
                continue
            if pattern is _EXP_RANGE:
                low = _years(match.group(1))
                high = _years(match.group(2))
                if low is None or high is None:
                    continue
                if low > high:
                    low, high = high, low
                return low, high
            if pattern is _EXP_PLUS:
                low = _years(match.group(1))
                if low is not None:
                    return low, None
                continue
            if pattern is _EXP_MIN:
                low = _years(match.group(1))
                if low is not None:
                    return low, None
                continue
            low = _years(match.group(1))
            if low is not None:
                return low, low

    for match in _EXP_FRESHER.finditer(clean):
        if _experience_context(clean, match.start()):
            return 0, 0
    return None


def _salary_line_ok(text: str, start: int) -> bool:
    line = _line(text, start)
    near = text[max(0, start - 100) : start + 120].casefold()
    if _SAL_NEGATIVE.search(line) or _SAL_NEGATIVE.search(near):
        return False
    if _SAL_CONTEXT.search(line):
        return True
    return _heading(text, start) == "salary"


def _unit_factor(unit: str) -> float | None:
    text = unit.casefold()
    if text in {"lpa", "lakh", "lakhs", "lac", "lacs"}:
        return 1.0
    if text in {"crore", "crores", "cr"}:
        return 100.0
    return None


def _total_factor(period: str) -> float:
    text = period.casefold().replace(" ", "")
    if "month" in text or text in {"pm", "monthly"}:
        return 12.0 / 100_000.0
    return 1.0 / 100_000.0


def _clean_lpa(
    low: float, high: float | None
) -> tuple[float, float | None] | None:
    if low <= 0 or low > 500:
        return None
    if high is not None:
        if high <= 0 or high > 500:
            return None
        if low > high:
            low, high = high, low
    return round(low, 1), None if high is None else round(high, 1)


def _single_total(value: float, period: str) -> tuple[float, float] | None:
    cleaned = _clean_lpa(value * _total_factor(period), None)
    if cleaned is None:
        return None
    return cleaned[0], cleaned[0]


def extract_salary(text: str | None) -> tuple[float, float | None] | None:
    """Extract an annual LPA range from a job description.

    Salary figures are accepted only with salary context or an explicit
    annual/monthly period. Budgets, funding, revenue, and project costs are
    ignored.
    """

    clean = _clean(text)
    if not clean:
        return None

    for match in _SAL_RANGE_UNIT.finditer(clean):
        if not _salary_line_ok(clean, match.start()):
            continue
        factor = _unit_factor(match.group(3))
        if factor is None:
            continue
        cleaned = _clean_lpa(
            float(match.group(1)) * factor,
            float(match.group(2)) * factor,
        )
        if cleaned is not None:
            return cleaned

    for match in _SAL_RANGE_TOTAL.finditer(clean):
        if not _salary_line_ok(clean, match.start()):
            continue
        factor = _total_factor(match.group(3))
        cleaned = _clean_lpa(
            float(match.group(1).replace(",", "")) * factor,
            float(match.group(2).replace(",", "")) * factor,
        )
        if cleaned is not None:
            return cleaned

    for match in _SAL_RANGE_K.finditer(clean):
        if not _salary_line_ok(clean, match.start()):
            continue
        cleaned = _clean_lpa(
            float(match.group(1)) * 0.12, float(match.group(2)) * 0.12
        )
        if cleaned is not None:
            return cleaned

    for match in _SAL_SINGLE_UNIT.finditer(clean):
        if not _salary_line_ok(clean, match.start()):
            continue
        factor = _unit_factor(match.group(3))
        if factor is None:
            continue
        value = float(match.group(2)) * factor
        qualifier = (match.group("qualifier") or "").casefold()
        if re.search(r"up\s*to|upto|maximum|max", qualifier):
            cleaned = _clean_lpa(value, value)
        elif re.search(r"from|starting\s+at|minimum", qualifier):
            cleaned = _clean_lpa(value, None)
        else:
            cleaned = _clean_lpa(value, value)
        if cleaned is not None:
            return cleaned

    for match in _SAL_SINGLE_TOTAL.finditer(clean):
        if not _salary_line_ok(clean, match.start()):
            continue
        cleaned = _single_total(
            float(match.group(1).replace(",", "")), match.group(2)
        )
        if cleaned is not None:
            return cleaned

    for match in _SAL_SINGLE_K.finditer(clean):
        if not _salary_line_ok(clean, match.start()):
            continue
        value = float(match.group(1)) * 0.12
        cleaned = _clean_lpa(value, value)
        if cleaned is not None:
            return cleaned

    return None


__all__ = ["extract_experience", "extract_salary"]
