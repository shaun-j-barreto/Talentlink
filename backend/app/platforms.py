from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PlatformInfo:
    id: str
    label: str
    short: str
    requires_login: bool
    server_side_recency: bool
    login_url: str = ""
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
        note="Public search feed; dates and JD snippets included.",
    ),
    PlatformInfo(
        id="linkedin",
        label="LinkedIn",
        short="LinkedIn",
        requires_login=True,
        server_side_recency=True,
        login_url="https://www.linkedin.com/login",
        note="Guest feed works without login; sign in once for saved-session limits and JDs.",
    ),
    PlatformInfo(
        id="indeed",
        label="Indeed",
        short="Indeed",
        requires_login=False,
        server_side_recency=True,
        login_url="https://secure.indeed.com/auth",
        note="Public search in Firefox; dates and full JDs included.",
    ),
    PlatformInfo(
        id="wellfound",
        label="Wellfound",
        short="Wellfound",
        requires_login=False,
        server_side_recency=False,
        login_url="https://wellfound.com/login",
        note="Public role pages with company, salary, and full JDs.",
    ),
    PlatformInfo(
        id="hirist",
        label="Hirist",
        short="Hirist",
        requires_login=False,
        server_side_recency=False,
        login_url="https://www.hirist.com/login",
        note="Public JSON search plus full job descriptions.",
    ),
    PlatformInfo(
        id="glassdoor",
        label="Glassdoor",
        short="Glassdoor",
        requires_login=False,
        server_side_recency=False,
        login_url="https://www.glassdoor.co.in/profile/login_input.htm",
    ),
    PlatformInfo(
        id="instahyre",
        label="Instahyre",
        short="Instahyre",
        requires_login=False,
        server_side_recency=False,
        login_url="https://www.instahyre.com/login/",
    ),
    PlatformInfo(
        id="cutshort",
        label="Cutshort",
        short="Cutshort",
        requires_login=False,
        server_side_recency=False,
        login_url="https://cutshort.io/login",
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
