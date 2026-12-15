from __future__ import annotations

import json
import random
import re
from datetime import datetime, timezone
from typing import Any

from .protocol import AdapterContext

_BLOCK_MARKERS = (
    "captcha",
    "are you a robot",
    "verify you are human",
    "unusual traffic",
    "access denied",
    "just a moment",
    "checking your browser",
    "enable javascript and cookies",
    "too many requests",
)


def clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\u00a0", " ").strip()
    return text or None


def as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def experience_text(low: Any, high: Any) -> str | None:
    low_int = as_int(low)
    high_int = as_int(high)
    if low_int is None and high_int is None:
        return None
    if low_int is not None and high_int is not None:
        if low_int == high_int:
            return f"{low_int} yrs"
        return f"{low_int}-{high_int} yrs"
    if low_int is not None:
        return f"{low_int}+ yrs"
    return f"Up to {high_int} yrs"


def salary_text(low: Any, high: Any) -> str | None:
    low_int = as_int(low)
    high_int = as_int(high)
    if not low_int and not high_int:
        return None
    if low_int and high_int and low_int != high_int:
        return f"{low_int} - {high_int}"
    return str(low_int or high_int)


def epoch_ms(value: Any) -> str | None:
    """Render a millisecond epoch as a string ingest can parse."""

    number = as_int(value)
    if number is None or number <= 0:
        return None
    return str(number)


def parse_next_data(html: str) -> dict[str, Any]:
    match = re.search(
        r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S
    )
    if not match:
        return {}
    try:
        parsed = json.loads(match.group(1))
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def extract_json_value(text: str, marker: str) -> Any:
    """Decode the JSON array/object that follows ``marker`` in a script.

    Search pages often inline a large JSON payload next to a well-known key
    (``"results":``). Sharing a strict JSON decoder is unsafe because the
    surrounding blob may be a JavaScript object literal, so only the value
    after the marker is decoded with bracket matching.
    """

    index = text.find(marker)
    if index < 0:
        return None
    start = index + len(marker)
    while start < len(text) and text[start] in " \t\r\n:":
        start += 1
    if start >= len(text):
        return None
    opener = text[start]
    if opener not in "[{":
        return None
    closer = "]" if opener == "[" else "}"
    depth = 0
    in_string = False
    escaped = False
    for position in range(start, len(text)):
        char = text[position]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                candidate = text[start : position + 1]
                try:
                    return json.loads(candidate)
                except (TypeError, ValueError):
                    return None
    return None


def blocked_reason(title: str | None, body: str | None) -> str | None:
    haystack = f"{title or ''}\n{body or ''}".casefold()[:12000]
    if any(marker in haystack for marker in _BLOCK_MARKERS):
        return (
            "The portal is showing a CAPTCHA, rate-limit, or bot-check page. "
            "Open it in a normal browser window, clear the check yourself, "
            "then try again. TalentLink does not bypass CAPTCHAs."
        )
    return None


def parse_epoch_seconds(value: Any) -> str | None:
    number = as_int(value)
    if number is None or number <= 0:
        return None
    if number > 10_000_000_000:
        # Already milliseconds.
        return str(number)
    try:
        parsed = datetime.fromtimestamp(number, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    if not 2000 <= parsed.year <= 2100:
        return None
    return parsed.isoformat()


async def pause(ctx: AdapterContext, *, extra: float = 0.0) -> None:
    low = ctx.settings.nav_delay_min_ms / 1000.0
    high = max(low, ctx.settings.nav_delay_max_ms / 1000.0)
    await ctx.pause(random.uniform(low, high) + extra)


__all__ = [
    "as_int",
    "blocked_reason",
    "clean",
    "epoch_ms",
    "experience_text",
    "extract_json_value",
    "parse_epoch_seconds",
    "parse_next_data",
    "pause",
    "salary_text",
]
