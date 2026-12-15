from __future__ import annotations

import json

from app.scrapers.wellfound import (
    parse_wellfound_detail,
    parse_wellfound_role,
    role_slug,
    wellfound_detail_url,
    wellfound_role_url,
)

ROLE_STATE = {
    "props": {
        "pageProps": {
            "apolloState": {
                "data": {
                    "JobListingSearchResult:5290780": {
                        "__typename": "JobListingSearchResult",
                        "id": "5290780",
                        "title": "Software Engineer II",
                        "slug": "software-engineer-ii",
                        "compensation": "$110k – $200k",
                        "jobType": "full-time",
                        "remote": True,
                        "locationNames": ["Santa Clara"],
                        "yearsExperienceMin": 2,
                        "yearsExperienceMax": 5,
                        "liveStartAt": 1796901331,
                        "atsSource": "AtsIntegration::Greenhouse::Listing",
                    },
                    "StartupResult:5268250": {
                        "__typename": "StartupResult",
                        "id": "5268250",
                        "name": "Oklo",
                        "highlightedJobListings": [
                            {"__ref": "JobListingSearchResult:5290780"}
                        ],
                    },
                }
            }
        }
    }
}


def role_html() -> str:
    payload = json.dumps(ROLE_STATE)
    return f'<html><script id="__NEXT_DATA__" type="application/json">{payload}</script></html>'


DETAIL = """
<script type="application/ld+json">
{"@context":"http://schema.org/","@type":"JobPosting","title":"Software Engineer II",
 "description":"<p>Build reactors.</p>","employmentType":["FULL_TIME"],
 "baseSalary":{"@type":"MonetaryAmount","value":{"@type":"QuantitativeValue","value":150000}}}
</script>
"""


def test_role_slug_and_urls():
    assert role_slug("Software Engineer") == "software-engineer"
    assert role_slug("C++ / Systems") == "c-systems"
    assert wellfound_role_url("devops") == "https://wellfound.com/role/r/devops"
    assert (
        wellfound_detail_url("5290780", "software-engineer-ii")
        == "https://wellfound.com/jobs/5290780-software-engineer-ii"
    )


def test_parse_role():
    jobs = parse_wellfound_role(role_html())
    assert len(jobs) == 1
    job = jobs[0]
    assert job.external_id == "5290780"
    assert job.title == "Software Engineer II"
    assert job.company == "Oklo"
    assert job.location == "Santa Clara (Remote)"
    assert job.remote == 1
    assert job.salary == "$110k – $200k"
    assert job.employment_type == "full-time"
    assert job.experience_text == "2-5 yrs"
    assert job.source_url == "https://wellfound.com/jobs/5290780-software-engineer-ii"


def test_parse_detail():
    detail = parse_wellfound_detail(DETAIL)
    assert detail["description"] == "<p>Build reactors.</p>"
    assert detail["employment_type"] == "full-time"
    assert detail["salary"] == "150000"
