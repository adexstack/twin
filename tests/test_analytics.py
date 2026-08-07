import json
import logging

import analytics


def _get_logged_event(caplog):
    for record in caplog.records:
        if record.message.startswith("analytics_event "):
            return json.loads(record.message[len("analytics_event ") :])
    return None


def test_known_event_with_allowed_metadata_is_logged(caplog):
    with caplog.at_level(logging.INFO, logger="analytics"):
        analytics.track_event(
            "cv_recommended",
            session_id="abc123",
            source="explicit",
            classification="AI_LLM",
            confidence_band="high",
            recommended_cv="AI_LLM_CV",
            alternative_cvs="PRINCIPAL_QE_CV,DATA_QUALITY_CV",
        )

    event = _get_logged_event(caplog)
    assert event == {
        "event": "cv_recommended",
        "session_id": "abc123",
        "source": "explicit",
        "classification": "AI_LLM",
        "confidence_band": "high",
        "recommended_cv": "AI_LLM_CV",
        "alternative_cvs": "PRINCIPAL_QE_CV,DATA_QUALITY_CV",
    }


def test_unrecognised_event_name_is_dropped_silently(caplog):
    with caplog.at_level(logging.INFO, logger="analytics"):
        analytics.track_event("totally_made_up_event", session_id="abc123")

    assert _get_logged_event(caplog) is None


def test_disallowed_metadata_keys_are_stripped_not_raised(caplog):
    with caplog.at_level(logging.INFO, logger="analytics"):
        analytics.track_event(
            "linkedin_clicked",
            session_id="abc123",
            visitor_email="someone@example.com",  # never allowed
        )

    event = _get_logged_event(caplog)
    assert event == {"event": "linkedin_clicked", "session_id": "abc123"}
    assert "visitor_email" not in json.dumps(event)


def test_tracking_never_raises_even_on_internal_failure(monkeypatch):
    def broken_dumps(*_a, **_k):
        raise RuntimeError("boom")

    monkeypatch.setattr("analytics.json.dumps", broken_dumps)

    # Must not raise -- an analytics failure can never break the caller's flow.
    analytics.track_event("contact_seyi_clicked", session_id="abc123")


def test_no_event_ever_carries_pii_shaped_keys():
    # Documents the contract: only coarse routing/session metadata is ever accepted.
    banned = {"email", "job_description", "message", "conversation", "cv_content", "name"}
    assert banned.isdisjoint(analytics.ALLOWED_METADATA_KEYS)


def test_all_nine_plan_events_are_registered():
    assert {
        "download_cv_opened",
        "cv_category_selected",
        "job_description_submitted",
        "cv_recommended",
        "recommended_cv_downloaded",
        "alternative_cv_downloaded",
        "linkedin_clicked",
        "github_clicked",
        "contact_seyi_clicked",
    } == analytics.EVENTS
