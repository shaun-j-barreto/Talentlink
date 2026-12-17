from __future__ import annotations

from app.services.dedupe import locations_compatible, title_similarity
from app.services.locations import canonicalize_location
from app.services.normalize import (
    group_key,
    jd_hash,
    normalize_company,
    normalize_location,
    normalize_text,
    normalize_title,
)


def test_normalize_text_collapses_punctuation():
    assert normalize_text("  Senior  DevOps / SRE  ") == "senior devops sre"
    assert normalize_text("C++ & .NET") == "c++ .net"
    assert normalize_text(None) == ""


def test_normalize_company_strips_legal_suffixes():
    assert normalize_company("Acme Systems Pvt. Ltd.") == "acme systems"
    assert normalize_company("The Acme Systems Private Limited") == "acme systems"
    assert normalize_company("Acme Technologies") == "acme technologies"
    assert normalize_company("Acme & Co.") == "acme"


def test_normalize_location_expands_aliases():
    assert normalize_location("Bangalore, Karnataka, India") == (
        "bengaluru karnataka india"
    )
    assert normalize_location("Bengaluru") == "bengaluru"
    assert normalize_location("New Delhi") == "delhi"
    assert normalize_location("Remote - Bangalore") == "remote bengaluru"
    assert normalize_location("Work from home") == "remote"
    assert normalize_location(None) == ""


def test_canonicalize_location_keeps_remote_and_city():
    assert canonicalize_location("Gurugram") == "delhi"
    assert canonicalize_location("Pimpri Chinchwad") == "pune"


def test_group_key_is_stable_across_case_and_suffixes():
    first = group_key("Senior DevOps Engineer", "Acme Systems Pvt. Ltd.", "Bangalore")
    second = group_key("senior devops engineer", "ACME SYSTEMS", "Bengaluru")
    assert first == second
    assert normalize_title("Senior DevOps") == "senior devops"


def test_jd_hash_ignores_case_and_punctuation():
    first = jd_hash("Kubernetes, Terraform & AWS.")
    second = jd_hash("kubernetes terraform aws")
    assert first == second
    assert jd_hash(None) is None
    assert jd_hash("") is None


def test_dedupe_helpers_are_conservative():
    assert title_similarity("DevOps Engineer", "DevOps Engineer") == 1.0
    assert title_similarity("DevOps Engineer", "Sales Manager") < 0.6
    assert locations_compatible("Bengaluru", "Bangalore")
    assert not locations_compatible("Bengaluru", "Pune")
    assert locations_compatible(None, "Pune")
    assert not locations_compatible("Remote", "Pune")
