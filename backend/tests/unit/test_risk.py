from __future__ import annotations

from app.services.risk import (
    ghost_score,
    is_agency_company,
    merge_flags,
    risk_level,
    scan_jd,
)


def test_scan_jd_flags_common_scam_phrases():
    flags = scan_jd(
        "Pay a refundable security deposit of Rs 5,000. "
        "Send your Aadhaar and PAN card. Contact hr@gmail.com or WhatsApp."
    )
    assert "upfront_fee" in flags
    assert "aadhaar_pan" in flags
    assert "free_email" in flags
    assert "whatsapp_contact" in flags
    assert risk_level(flags) == "high"


def test_scan_jd_leaves_normal_descriptions_alone():
    flags = scan_jd(
        "We are hiring a DevOps engineer to manage Kubernetes, Terraform, "
        "and AWS. Apply through our careers portal."
    )
    assert flags == []
    assert risk_level(flags) == "none"


def test_risk_level_bands():
    assert risk_level(["whatsapp_contact"]) == "low"
    assert risk_level(["free_email"]) == "medium"
    assert risk_level(["bank_details"]) == "high"
    assert risk_level(["whatsapp_contact", "free_email"]) == "medium"


def test_agency_detection_avoids_product_companies():
    assert is_agency_company("Acme Staffing Solutions")
    assert is_agency_company("Talent Recruitment Partners")
    assert not is_agency_company("Acme Systems")
    assert not is_agency_company("Globex Technologies")


def test_merge_flags_is_stable():
    assert merge_flags(["a", "b"], ["b", "c"]) == ["a", "b", "c"]


def test_ghost_score_is_conservative():
    assert ghost_score() == 0.0
    assert ghost_score(repost_count=5) > 0
    assert ghost_score(has_description=False) > 0
    assert ghost_score(age_days=90) > 0
    assert ghost_score(
        repost_count=50, company_job_count=500, has_description=False,
        age_days=365,
    ) <= 1.0
