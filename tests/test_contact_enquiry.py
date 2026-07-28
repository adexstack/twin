import tools


def test_rejects_invalid_email_without_pushing(monkeypatch):
    called = False

    def fake_push(text):
        nonlocal called
        called = True

    monkeypatch.setattr("tools.push", fake_push)

    result = tools.submit_contact_enquiry(email="not-an-email")

    assert result == {"recorded": False, "reason": "invalid email format"}
    assert called is False


def test_successful_submission_pushes_all_fields(monkeypatch):
    pushed = []
    monkeypatch.setattr("tools.push", lambda text: pushed.append(text))

    result = tools.submit_contact_enquiry(
        email="recruiter@example.com",
        name="Jane Recruiter",
        role_title="Principal Test Engineer",
        company="Acme Corp",
        job_description="Looking for SDET leadership.",
        message="Would love to chat.",
    )

    assert result == {"recorded": True}
    assert len(pushed) == 1
    body = pushed[0]
    assert "Jane Recruiter" in body
    assert "recruiter@example.com" in body
    assert "Principal Test Engineer" in body
    assert "Acme Corp" in body
    assert "Looking for SDET leadership." in body
    assert "Would love to chat." in body


def test_minimal_submission_only_requires_email(monkeypatch):
    pushed = []
    monkeypatch.setattr("tools.push", lambda text: pushed.append(text))

    result = tools.submit_contact_enquiry(email="recruiter@example.com")

    assert result == {"recorded": True}
    assert "a recruiter" in pushed[0]


def test_pushover_failure_does_not_raise(monkeypatch):
    import requests

    def raise_error(text):
        raise requests.RequestException("pushover is down")

    monkeypatch.setattr("tools.push", raise_error)

    result = tools.submit_contact_enquiry(email="recruiter@example.com")

    assert result == {"recorded": False, "reason": "notification service unavailable"}


def test_long_job_description_and_message_are_truncated(monkeypatch):
    pushed = []
    monkeypatch.setattr("tools.push", lambda text: pushed.append(text))

    long_text = "x" * 2000
    tools.submit_contact_enquiry(
        email="recruiter@example.com", job_description=long_text, message=long_text
    )

    body = pushed[0]
    # Comfortably under Pushover's ~1024-char message limit even with both fields.
    assert len(body) < 1200
    assert "…" in body
