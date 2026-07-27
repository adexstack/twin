import pytest
import requests

import tools

# Captured at import time, before conftest's autouse `recorded_pushes` fixture swaps
# `tools.push` out -- the test below exercises the real implementation, not a double.
REAL_PUSH = tools.push


def test_pushover_failure_does_not_raise_for_user_details(monkeypatch):
    def raise_error(*a, **k):
        raise requests.RequestException("pushover is down")

    monkeypatch.setattr("tools.push", raise_error)

    result = tools.record_user_details(email="visitor@example.com")

    assert result == {"recorded": False, "reason": "notification service unavailable"}


def test_pushover_failure_does_not_raise_for_unknown_question(monkeypatch):
    def raise_error(*a, **k):
        raise requests.RequestException("pushover is down")

    monkeypatch.setattr("tools.push", raise_error)

    result = tools.record_unknown_question("What year did Seyi join Google?")

    assert result == {"recorded": False, "reason": "notification service unavailable"}


def test_pushover_success_reports_recorded(monkeypatch):
    monkeypatch.setattr("tools.push", lambda text: None)

    result = tools.record_user_details(email="visitor@example.com")

    assert result == {"recorded": True}


def test_record_user_details_rejects_invalid_email(monkeypatch):
    called = False

    def fake_push(text):
        nonlocal called
        called = True

    monkeypatch.setattr("tools.push", fake_push)

    result = tools.record_user_details(email="not-an-email")

    assert result == {"recorded": False, "reason": "invalid email format"}
    assert called is False  # never even attempted to notify on a bad address


def test_push_raises_for_non_2xx_response(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            raise requests.HTTPError("500 Server Error")

    monkeypatch.setattr("requests.post", lambda *a, **k: FakeResponse())
    monkeypatch.setattr("tools.push", REAL_PUSH)

    with pytest.raises(requests.HTTPError):
        tools.push("hello")


def test_mask_email_hides_local_part():
    assert tools.mask_email("visitor@example.com") == "v***@example.com"


def test_mask_email_handles_no_domain():
    assert tools.mask_email("not-an-email") == "***"
