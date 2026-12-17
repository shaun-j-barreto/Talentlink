from __future__ import annotations

from app.services.liveness import looks_closed


def test_looks_closed_matches_common_markers():
    assert looks_closed("This job is no longer available.")
    assert looks_closed("We are no longer accepting applications for this role.")
    assert looks_closed("The position has been filled.")


def test_looks_closed_ignores_normal_descriptions():
    assert not looks_closed("We are hiring a DevOps engineer.")
    assert not looks_closed(None)
    assert not looks_closed("")
