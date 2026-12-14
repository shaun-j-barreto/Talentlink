from __future__ import annotations

import re
from urllib.parse import parse_qs, parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = {
    "trk",
    "trackingid",
    "ref",
    "refid",
    "vjs",
    "tk",
    "from",
    "advn",
    "gclid",
    "fbclid",
    "mc_cid",
    "mc_eid",
    "campaignid",
    "partnerid",
    "originalurl",
    "pos",
    "ao",
    "s",
    "guid",
    "tto",
    "srsltid",
}


def _split(url: str):
    if not url:
        raise ValueError("empty url")
    if url.startswith("//"):
        url = "https:" + url
    elif not url.startswith(("http://", "https://")):
        url = "https://" + url.lstrip("/")
    return urlsplit(url)


def _strip_tracking(query: str) -> str:
    pairs = []
    for key, value in parse_qsl(query, keep_blank_values=False):
        lowered = key.casefold()
        if lowered.startswith("utm_"):
            continue
        if lowered in TRACKING_PARAMS:
            continue
        pairs.append((key, value))
    pairs.sort()
    return urlencode(pairs)


def _generic(url: str) -> str:
    parts = _split(url)
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    scheme = "https" if parts.scheme in ("http", "https") else parts.scheme
    return urlunsplit((scheme, host, parts.path.rstrip("/") or "/", _strip_tracking(parts.query), ""))


def _digits(value: str | None) -> str | None:
    if not value:
        return None
    match = re.search(r"(\d{4,})", str(value))
    return match.group(1) if match else None


def canonicalize(
    platform: str, url: str, external_id: str | None = None
) -> tuple[str, str | None]:
    """Return ``(canonical_url, external_id)`` for a scraped listing.

    The canonical URL is what the UI shows and what the user opens. It must
    point at the real posting, never at a tracking or aggregator redirect.
    """

    platform = platform.casefold()
    parts = _split(url)
    path = parts.path
    query = parse_qs(parts.query)

    if platform == "linkedin":
        match = re.search(r"/jobs/view/(\d+)", path)
        job_id = (
            _digits(external_id)
            or (match.group(1) if match else None)
            or _digits((query.get("currentJobId") or [""])[0])
            or _digits((query.get("jobId") or [""])[0])
        )
        if job_id:
            return f"https://www.linkedin.com/jobs/view/{job_id}/", job_id
        return _generic(url), None

    if platform == "naukri":
        match = re.search(r"-(\d{5,})/?$", path)
        job_id = (
            _digits(external_id)
            or (match.group(1) if match else None)
            or _digits((query.get("jobId") or [""])[0])
        )
        if path.startswith("/job-listings"):
            return f"https://www.naukri.com{path.rstrip('/')}", job_id
        return _generic(url), job_id

    if platform == "indeed":
        job_key = (
            (query.get("jk") or [""])[0]
            or (query.get("vjk") or [""])[0]
            or (external_id or "")
        )
        job_key = job_key.strip()
        if job_key and re.fullmatch(r"[A-Za-z0-9]{6,40}", job_key):
            return f"https://in.indeed.com/viewjob?jk={job_key}", job_key
        return _generic(url), None

    if platform == "wellfound":
        match = re.search(r"/jobs/(\d+)(?:-([^/?#]+))?", path)
        if match:
            job_id = _digits(external_id) or match.group(1)
            slug = match.group(2)
            suffix = f"-{slug}" if slug else ""
            return f"https://wellfound.com/jobs/{job_id}{suffix}", job_id
        return _generic(url), _digits(external_id)

    if platform == "hirist":
        match = re.search(r"/j/([^/?#]+)", path)
        if match:
            segment = match.group(1).strip("/")
            job_id = _digits(external_id) or _digits(segment)
            return f"https://www.hirist.tech/j/{segment}", job_id
        return _generic(url), _digits(external_id)

    if platform == "glassdoor":
        listing_id = (
            (query.get("jobListingId") or [""])[0]
            or _digits(external_id)
        )
        match = re.search(r"/job-listing/([^/?#]+)", path)
        if match and listing_id:
            slug = match.group(1)
            return (
                f"https://www.glassdoor.co.in/job-listing/{slug}"
                f"?jobListingId={listing_id}",
                listing_id,
            )
        if match:
            return f"https://www.glassdoor.co.in/job-listing/{match.group(1)}", None
        if listing_id:
            return (
                f"https://www.glassdoor.co.in/job-listing/?jobListingId={listing_id}",
                listing_id,
            )
        return _generic(url), None

    if platform == "instahyre":
        match = re.search(r"/opportunity/([^/?#]+)", path)
        if match:
            job_id = _digits(external_id) or _digits(match.group(1))
            if job_id:
                return f"https://www.instahyre.com/opportunity/{job_id}", job_id
            return f"https://www.instahyre.com/opportunity/{match.group(1)}", None
        return _generic(url), _digits(external_id)

    if platform == "cutshort":
        match = re.search(r"/job/([^/?#]+)", path)
        if match:
            segment = match.group(1).strip("/")
            job_id = _digits(external_id) or _digits(segment)
            return f"https://cutshort.io/job/{segment}", job_id
        return _generic(url), _digits(external_id)

    if platform == "fake":
        return _generic(url), external_id

    return _generic(url), _digits(external_id)


def dedupe_key(title: str | None, company: str | None, location: str | None = None) -> str:
    def norm(value: str | None) -> str:
        if not value:
            return ""
        lowered = re.sub(r"[^a-z0-9]+", " ", value.casefold())
        return " ".join(lowered.split())

    key = "|".join(norm(part) for part in (company, title, location))
    return key[:256]
