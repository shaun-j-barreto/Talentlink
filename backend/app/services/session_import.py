from __future__ import annotations

import json
import logging
import os
from typing import Any
from urllib.parse import urlsplit

from ..config import Settings
from ..platforms import PlatformInfo
from ..utils import utc_now_iso
from .sessions import meta_path

logger = logging.getLogger(__name__)

# A cookie export is small. These caps stop an accidental huge paste from
# filling the local database or session directory.
MAX_RAW_BYTES = 512_000
MAX_COOKIES = 500


class CookieImportError(ValueError):
    """A pasted/uploaded cookie export could not be used."""


def _load_cookie_list(raw: str) -> list[dict[str, Any]]:
    if not raw.strip():
        raise CookieImportError("Paste a cookie export first.")
    if len(raw.encode("utf-8")) > MAX_RAW_BYTES:
        raise CookieImportError("That export is too large to import.")

    try:
        data = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise CookieImportError(
            "That is not valid JSON. Export cookies as JSON and paste the "
            "whole file."
        ) from exc

    if isinstance(data, dict):
        data = data.get("cookies")
    if not isinstance(data, list):
        raise CookieImportError(
            "Expected a JSON list of cookies, or an object with a "
            "\"cookies\" list."
        )
    if len(data) > MAX_COOKIES:
        raise CookieImportError("That export contains too many cookies.")

    cookies = [item for item in data if isinstance(item, dict)]
    if not cookies:
        raise CookieImportError("That export does not contain any cookies.")
    return cookies


def _cookie_domain(cookie: dict[str, Any]) -> str | None:
    domain = cookie.get("domain")
    if isinstance(domain, str) and domain.strip():
        return domain.strip()
    url = cookie.get("url")
    if isinstance(url, str) and url.strip():
        host = urlsplit(url).hostname
        if host:
            return host
    return None


def _domain_matches(domain: str, allowed: tuple[str, ...]) -> bool:
    host = domain.lstrip(".").casefold()
    return any(
        host == suffix.casefold() or host.endswith(f".{suffix.casefold()}")
        for suffix in allowed
    )


def _expires(cookie: dict[str, Any]) -> float:
    if cookie.get("session") is True:
        return -1
    value = cookie.get("expires", cookie.get("expirationDate"))
    if value is None:
        return -1
    try:
        number = float(value)
    except (TypeError, ValueError):
        return -1
    return number if number > 0 else -1


def _same_site(value: Any) -> str:
    text = str(value or "").casefold().replace("_", "").replace("-", "")
    if text in ("none", "norestriction"):
        return "None"
    if text == "strict":
        return "Strict"
    return "Lax"


def _normalise_cookie(
    cookie: dict[str, Any], domains: tuple[str, ...]
) -> dict[str, Any] | None:
    name = str(cookie.get("name") or "").strip()
    if not name:
        return None
    domain = _cookie_domain(cookie)
    if not domain or not _domain_matches(domain, domains):
        return None

    value = cookie.get("value")
    path = str(cookie.get("path") or "/")
    if not path.startswith("/"):
        path = f"/{path}"
    return {
        "name": name,
        "value": "" if value is None else str(value),
        "domain": domain,
        "path": path,
        "expires": _expires(cookie),
        "httpOnly": bool(cookie.get("httpOnly")),
        "secure": bool(cookie.get("secure")),
        "sameSite": _same_site(cookie.get("sameSite")),
    }


def normalise_cookies(
    cookies: list[dict[str, Any]], domains: tuple[str, ...]
) -> list[dict[str, Any]]:
    """Keep only cookies for the platform domain, de-duplicated."""

    seen: dict[tuple[str, str, str], dict[str, Any]] = {}
    for cookie in cookies:
        normalised = _normalise_cookie(cookie, domains)
        if normalised is None:
            continue
        key = (
            normalised["name"],
            normalised["domain"],
            normalised["path"],
        )
        seen[key] = normalised
    return list(seen.values())


def import_session(
    settings: Settings,
    platform: PlatformInfo,
    raw: str,
    browser: str | None = None,
) -> int:
    """Save an imported browser session for a platform.

    Only cookies whose domain belongs to the portal are kept. The user is
    responsible for exporting while signed in; no cookie values are logged.
    """

    if not platform.cookie_domains:
        raise CookieImportError(
            f"Session import is not available for {platform.label}."
        )

    cookies = normalise_cookies(
        _load_cookie_list(raw), platform.cookie_domains
    )
    if not cookies:
        expected = ", ".join(platform.cookie_domains)
        raise CookieImportError(
            f"No {platform.label} cookies were found. Export cookies while "
            f"signed in on the {expected} site."
        )

    settings.sessions_dir.mkdir(parents=True, exist_ok=True)
    path = settings.sessions_dir / f"{platform.id}.json"
    temporary = path.with_name(f"{path.name}.tmp")
    payload = {"cookies": cookies, "origins": []}
    try:
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        os.chmod(path, 0o600)
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        raise CookieImportError(
            "Could not write the imported session to disk."
        ) from exc

    label = (browser or "").strip()[:40] or "Browser import"
    meta = meta_path(settings, platform.id)
    try:
        meta.write_text(
            json.dumps(
                {
                    "saved_at": utc_now_iso(),
                    "method": "imported",
                    "browser": label,
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        os.chmod(meta, 0o600)
    except OSError:  # pragma: no cover - best effort
        logger.warning(
            "could not write session metadata for %s", platform.id, exc_info=True
        )

    logger.info(
        "imported %d cookie(s) for %s from %s",
        len(cookies),
        platform.id,
        label,
    )
    return len(cookies)


__all__ = [
    "CookieImportError",
    "import_session",
    "normalise_cookies",
]
