from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PlatformInfo:
    id: str
    label: str
    short: str
    requires_login: bool
    server_side_recency: bool
    max_keywords: int = 5
    login_url: str = ""
    cookie_domains: tuple[str, ...] = ()
    dev_only: bool = False
    note: str = ""


PLATFORM_INFOS: tuple[PlatformInfo, ...] = (
    PlatformInfo(
        id="naukri",
        label="Naukri",
        short="Naukri",
        requires_login=False,
        server_side_recency=True,
        login_url="https://www.naukri.com/mnjuser/login",
        cookie_domains=("naukri.com",),
        note="Public search feed; dates and JD snippets included.",
    ),
    PlatformInfo(
        id="linkedin",
        label="LinkedIn",
        short="LinkedIn",
        requires_login=True,
        server_side_recency=True,
        login_url="https://www.linkedin.com/login",
        cookie_domains=("linkedin.com",),
        note="Guest feed works without login; sign in once for saved-session limits and JDs.",
    ),
    PlatformInfo(
        id="indeed",
        label="Indeed",
        short="Indeed",
        requires_login=False,
        server_side_recency=True,
        login_url="https://secure.indeed.com/auth",
        cookie_domains=("indeed.com",),
        note="Public search in Firefox; dates and full JDs included.",
    ),
    PlatformInfo(
        id="wellfound",
        label="Wellfound",
        short="Wellfound",
        requires_login=False,
        server_side_recency=False,
        login_url="https://wellfound.com/login",
        cookie_domains=("wellfound.com",),
        note="Public role pages with company, salary, and full JDs.",
    ),
    PlatformInfo(
        id="hirist",
        label="Hirist",
        short="Hirist",
        requires_login=False,
        server_side_recency=False,
        login_url="https://www.hirist.com/login",
        cookie_domains=("hirist.com",),
        note="Public JSON search plus full job descriptions.",
    ),
    PlatformInfo(
        id="glassdoor",
        label="Glassdoor",
        short="Glassdoor",
        requires_login=False,
        server_side_recency=False,
        login_url="https://www.glassdoor.co.in/profile/login_input.htm",
        cookie_domains=("glassdoor.co.in", "glassdoor.com"),
    ),
    PlatformInfo(
        id="instahyre",
        label="Instahyre",
        short="Instahyre",
        requires_login=False,
        server_side_recency=False,
        login_url="https://www.instahyre.com/login/",
        cookie_domains=("instahyre.com",),
    ),
    PlatformInfo(
        id="cutshort",
        label="Cutshort",
        short="Cutshort",
        requires_login=False,
        server_side_recency=False,
        login_url="https://cutshort.io/login",
        cookie_domains=("cutshort.io",),
    ),
    PlatformInfo(
        id="fake",
        label="Demo (sample data)",
        short="Demo",
        requires_login=False,
        server_side_recency=False,
        dev_only=True,
        note="Local sample jobs used to exercise the pipeline.",
    ),
)

PLATFORM_BY_ID: dict[str, PlatformInfo] = {p.id: p for p in PLATFORM_INFOS}
PLATFORM_IDS: tuple[str, ...] = tuple(p.id for p in PLATFORM_INFOS)
