from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from dateutil import parser as dateutil_parser

from ..schemas import (
    CustomRecency,
    DaysRecency,
    HoursRecency,
    Recency,
    TodayRecency,
)
from ..utils import to_iso

_EPOCH_RE = re.compile(r"^\d{10}$|^\d{13}$")
_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ].*)?$")
_DMY_RE = re.compile(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$")
_RELATIVE_RE = re.compile(
    r"(?P<num>\d+)\s*\+?\s*(?P<unit>minutes?|mins?|hours?|hrs?|days?|weeks?|"
    r"months?|mos?|years?|yrs?|d|h|w|y)\b"
)
_PREFIX_RE = re.compile(
    r"^(?:posted|reposted|listed|added|active|updated|published)\s*[:\-]?\s*"
)
_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")


def timezone_for(name: str) -> ZoneInfo:
    return ZoneInfo(name)


def local_now(tz: ZoneInfo, now: datetime | None = None) -> datetime:
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(tz)


def local_midnight(day: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=tz)


def parse_posted(
    value: str | int | float | None,
    *,
    now: datetime | None = None,
    tz: ZoneInfo,
) -> tuple[str | None, str]:
    """Return (ISO-8601 UTC timestamp, confidence) for a posting date.

    Confidence is ``exact`` for absolute dates, ``relative`` for
    "3 days ago" style text, and ``unknown`` when nothing can be parsed.
    Day-granular sources are anchored to local midnight so that "today"
    and day-based windows behave sensibly.
    """

    current = local_now(tz, now)
    if value is None:
        return None, "unknown"
    if isinstance(value, (int, float)):
        return _from_epoch(value, tz)

    raw = str(value).replace("\u00a0", " ").strip()
    if not raw:
        return None, "unknown"

    lowered = raw.lower()
    lowered = _PREFIX_RE.sub("", lowered).strip()

    epoch = _from_epoch_string(lowered, tz)
    if epoch is not None:
        return epoch

    iso = _from_iso(raw, tz)
    if iso is not None:
        return iso

    dmy = _DMY_RE.match(raw)
    if dmy:
        day, month, year = (int(part) for part in dmy.groups())
        try:
            parsed = date(year, month, day)
        except ValueError:
            return None, "unknown"
        return to_iso(local_midnight(parsed, tz)), "exact"

    relative = _from_relative(lowered, current, tz)
    if relative is not None:
        return relative

    absolute = _from_absolute(raw, tz, current)
    if absolute is not None:
        return absolute

    return None, "unknown"


def _from_epoch_string(text: str, tz: ZoneInfo) -> tuple[str, str] | None:
    if not _EPOCH_RE.match(text):
        return None
    return _from_epoch(int(text), tz)


def _from_epoch(value: int | float, tz: ZoneInfo) -> tuple[str | None, str]:
    number = float(value)
    if number > 10_000_000_000:  # milliseconds
        number = number / 1000.0
    try:
        parsed = datetime.fromtimestamp(number, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None, "unknown"
    if not (2000 <= parsed.year <= 2100):
        return None, "unknown"
    return to_iso(parsed), "exact"


def _from_iso(raw: str, tz: ZoneInfo) -> tuple[str, str] | None:
    if not _ISO_RE.match(raw):
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        if len(raw) == 10:
            parsed = local_midnight(parsed.date(), tz)
        else:
            parsed = parsed.replace(tzinfo=tz)
    return to_iso(parsed), "exact"


def _from_relative(
    text: str, current: datetime, tz: ZoneInfo
) -> tuple[str, str] | None:
    if any(
        marker in text
        for marker in ("just now", "today", "few minutes", "few hours", "moment")
    ):
        if "few hours" in text:
            return to_iso(current - timedelta(hours=3)), "relative"
        if "few minutes" in text:
            return to_iso(current - timedelta(minutes=5)), "relative"
        return to_iso(current), "relative"

    if "yesterday" in text:
        target = local_midnight(current.date() - timedelta(days=1), tz)
        return to_iso(target), "relative"

    match = _RELATIVE_RE.search(text)
    if not match:
        return None

    try:
        amount = int(match.group("num"))
    except (TypeError, ValueError):
        return None
    unit = match.group("unit")

    if unit.startswith(("minute", "min")):
        return to_iso(current - timedelta(minutes=amount)), "relative"
    if unit.startswith(("hour", "hr")):
        return to_iso(current - timedelta(hours=amount)), "relative"

    if unit.startswith(("week", "w")):
        days = amount * 7
    elif unit.startswith(("month", "mo")):
        days = amount * 30
    elif unit.startswith(("year", "yr", "y")):
        days = amount * 365
    else:
        days = amount

    target = local_midnight(current.date() - timedelta(days=days), tz)
    return to_iso(target), "relative"


def _from_absolute(
    raw: str, tz: ZoneInfo, current: datetime
) -> tuple[str, str] | None:
    try:
        parsed = dateutil_parser.parse(raw, dayfirst=True)
    except (ValueError, OverflowError, TypeError):
        return None
    if not (2000 <= parsed.year <= 2100):
        return None
    if _TIME_RE.search(raw):
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=tz)
        result = parsed.astimezone(timezone.utc)
    else:
        result = local_midnight(parsed.date(), tz)
    if result > current + timedelta(days=1):
        return None
    return to_iso(result), "exact"


def recency_bounds(
    recency: Recency, now: datetime | None, tz: ZoneInfo
) -> tuple[datetime, datetime]:
    current = local_now(tz, now)
    if isinstance(recency, TodayRecency):
        return local_midnight(current.date(), tz), current
    if isinstance(recency, HoursRecency):
        return current - timedelta(hours=recency.value), current
    if isinstance(recency, DaysRecency):
        return current - timedelta(days=recency.value), current
    if isinstance(recency, CustomRecency):
        start = local_midnight(recency.from_, tz)
        end = local_midnight(recency.to + timedelta(days=1), tz)
        return start, end
    raise TypeError(f"unsupported recency: {recency!r}")


def within_recency(
    posted_at: str | None,
    recency: Recency,
    *,
    now: datetime | None,
    tz: ZoneInfo,
    include_unknown: bool = False,
) -> bool:
    if not posted_at:
        return include_unknown
    try:
        posted = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
    except ValueError:
        return include_unknown
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=timezone.utc)
    start, end = recency_bounds(recency, now, tz)
    return start <= posted < end


def freshness(
    posted_at: str | None,
    recency: Recency,
    *,
    now: datetime | None,
    tz: ZoneInfo,
) -> float:
    if not posted_at:
        return 0.0
    try:
        posted = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=timezone.utc)
    current = local_now(tz, now)
    start, end = recency_bounds(recency, now, tz)
    window = max((end - start).total_seconds(), 1.0)
    age = max((current - posted).total_seconds(), 0.0)
    return max(0.0, min(1.0, 1.0 - age / window))


def recency_label(recency: Recency) -> str:
    if isinstance(recency, TodayRecency):
        return "today"
    if isinstance(recency, HoursRecency):
        return f"last {recency.value}h"
    if isinstance(recency, DaysRecency):
        return f"last {recency.value}d"
    return f"{recency.from_.isoformat()} to {recency.to.isoformat()}"
