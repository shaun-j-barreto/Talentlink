from __future__ import annotations

from app.services.locations import (
    location_terms,
    matched_location,
    matches_location,
    split_locations,
)


def test_split_locations_accepts_commas_and_semicolons():
    assert split_locations("Bangalore, Delhi; Mumbai\nPune") == [
        "Bangalore",
        "Delhi",
        "Mumbai",
        "Pune",
    ]
    assert split_locations("  ") == []


def test_city_aliases_match_common_portal_spellings():
    assert matches_location("Bengaluru, Karnataka", ["Bangalore"])
    assert matches_location("Bangalore, India", ["Bengaluru"])
    assert matches_location("New Delhi", ["Delhi"])
    assert matches_location("Navi Mumbai", ["Mumbai"])
    assert matches_location("Gurugram, Haryana", ["Delhi NCR"])
    assert matches_location("Pune, Maharashtra", ["Mumbai", "Pune"])


def test_state_names_match_when_present():
    assert matches_location("Bengaluru, Karnataka", ["Karnataka"])
    assert matches_location("Mumbai, Maharashtra", ["Maharashtra"])
    assert not matches_location("Chennai, Tamil Nadu", ["Karnataka"])


def test_non_matching_and_empty_locations():
    assert not matches_location("Chennai, Tamil Nadu", ["Bangalore", "Delhi"])
    assert matches_location(None, []) is True
    assert matches_location("Chennai", []) is True
    assert matches_location(None, ["Bangalore"]) is False


def test_matched_location_returns_the_user_label():
    assert (
        matched_location("Bengaluru, Karnataka", ["Delhi", "Bangalore"])
        == "Bangalore"
    )
    assert (
        matched_location("Hyderabad, Telangana", ["Pune", "Hyderabad"])
        == "Hyderabad"
    )
    assert matched_location("Chennai", ["Delhi"]) is None


def test_location_terms_expand_and_deduplicate():
    terms = location_terms(["Bangalore", "Delhi", "Bangalore"])
    assert "bengaluru" in terms
    assert "bangalore" in terms
    assert "noida" in terms
    assert len(terms) == len(set(terms))
