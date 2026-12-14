from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.schemas import CustomRecency, DaysRecency, HoursRecency, TodayRecency
from app.services.dates import (
    parse_posted,
    recency_bounds,
    to_iso,
    within_recency,
)


@pytest.mark.parametrize(
    ("value", "expected", "confidence"),
    [
        (
            "2 hours ago",
            "2026-12-14T02:30:00+00:00",
            "relative",
        ),
        (
            "3 days ago",
            "2026-12-10T18:30:00+00:00",
            "relative",
        ),
        (
            "yesterday",
            "2026-12-12T18:30:00+00:00",
            "relative",
        ),
        (
            "2 weeks ago",
            "2026-11-29T18:30:00+00:00",
            "relative",
        ),
        (
            "30+ days ago",
            "2026-11-13T18:30:00+00:00",
            "relative",
        ),
        (
            "14 Apr 2026",
            "2026-04-13T18:30:00+00:00",
            "exact",
        ),
        (
            "2026-12-10T00:00:00Z",
            "2026-12-10T00:00:00+00:00",
            "exact",
        ),
        (
            "just now",
            "2026-12-14T04:30:00+00:00",
            "relative",
        ),
    ],
)
def test_parse_posted(value, expected, confidence, tz, fixed_now):
    posted_at, parsed_confidence = parse_posted(value, now=fixed_now, tz=tz)
    assert posted_at == expected
    assert parsed_confidence == confidence


def test_parse_epoch_milliseconds(tz, fixed_now):
    moment = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
    posted_at, confidence = parse_posted(
        int(moment.timestamp() * 1000), now=fixed_now, tz=tz
    )
    assert posted_at == to_iso(moment)
    assert confidence == "exact"


def test_parse_unknown(tz, fixed_now):
    assert parse_posted("", now=fixed_now, tz=tz) == (None, "unknown")
    assert parse_posted("react developer", now=fixed_now, tz=tz) == (
        None,
        "unknown",
    )


def test_today_window_excludes_yesterday(tz, fixed_now):
    yesterday = to_iso(
        datetime(2026, 12, 13, 0, 0, tzinfo=tz)
    )
    assert not within_recency(
        yesterday,
        TodayRecency(),
        now=fixed_now,
        tz=tz,
    )


def test_days_window_and_unknown_dates(tz, fixed_now):
    eight_days_ago = to_iso(fixed_now - timedelta(days=8))
    recency = DaysRecency(value=7)
    assert not within_recency(eight_days_ago, recency, now=fixed_now, tz=tz)
    assert not within_recency(None, recency, now=fixed_now, tz=tz)
    assert within_recency(
        None, recency, now=fixed_now, tz=tz, include_unknown=True
    )


def test_hours_window(tz, fixed_now):
    three_hours_ago = to_iso(fixed_now - timedelta(hours=3))
    assert within_recency(
        three_hours_ago, HoursRecency(value=4), now=fixed_now, tz=tz
    )
    assert not within_recency(
        three_hours_ago, HoursRecency(value=2), now=fixed_now, tz=tz
    )


def test_custom_window_is_inclusive(tz, fixed_now):
    recency = CustomRecency(from_="2026-12-01", to="2026-12-10")
    start, end = recency_bounds(recency, fixed_now, tz)
    assert start == datetime(2026, 12, 1, 0, 0, tzinfo=tz)
    assert end == datetime(2026, 12, 11, 0, 0, tzinfo=tz)
    inside = to_iso(datetime(2026, 12, 10, 18, 0, tzinfo=tz))
    outside = to_iso(datetime(2026, 12, 11, 0, 0, tzinfo=tz))
    assert within_recency(inside, recency, now=fixed_now, tz=tz)
    assert not within_recency(outside, recency, now=fixed_now, tz=tz)
