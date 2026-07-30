"""Cost and abuse ceilings for a public, unauthenticated endpoint.

`history` is client-supplied -- Gradio round-trips the chatbot value through the browser
-- so neither its length nor the message length can be trusted. These tests pin the
guards that bound what reaches the model and what reaches the owner's phone.
"""

import app
import tools
from tests.fakes import FakeStream, make_chunk


def _capture_create_kwargs(monkeypatch, captured: dict):
    def fake_create(*args, **kwargs):
        captured.update(kwargs)
        return FakeStream([make_chunk(content="Answer."), make_chunk(finish_reason="stop")])

    monkeypatch.setattr(app.openai.chat.completions, "create", fake_create)


class TestMessageLengthCap:
    def test_oversized_message_is_rejected_without_calling_the_model(self, monkeypatch):
        def fail_if_called(*args, **kwargs):
            raise AssertionError("the model must not be called for an oversized message")

        monkeypatch.setattr(app.openai.chat.completions, "create", fail_if_called)

        yielded = list(app.chat("x" * (app.MAX_MESSAGE_CHARS + 1), []))

        assert yielded == [app.TRUNCATION_NOTICE]

    def test_message_at_the_limit_is_still_answered(self, monkeypatch):
        captured: dict = {}
        _capture_create_kwargs(monkeypatch, captured)

        yielded = list(app.chat("x" * app.MAX_MESSAGE_CHARS, []))

        assert yielded[-1] == "Answer."


class TestHistoryTrimming:
    def test_history_is_capped_by_message_count(self):
        history = [{"role": "user", "content": f"q{i}"} for i in range(200)]

        trimmed = app._trim_history(history)

        assert len(trimmed) == app.MAX_HISTORY_MESSAGES
        # The most recent turns are the ones that carry context, so the tail is kept.
        assert trimmed[-1] == {"role": "user", "content": "q199"}

    def test_history_is_capped_by_total_characters(self):
        # Few messages, each enormous -- the count cap alone would let this through.
        history = [{"role": "user", "content": "x" * 10_000} for _ in range(6)]

        trimmed = app._trim_history(history)

        total = sum(len(entry["content"]) for entry in trimmed)
        assert total <= app.MAX_HISTORY_CHARS

    def test_trimming_does_not_mutate_the_caller_history(self):
        history = [{"role": "user", "content": f"q{i}"} for i in range(200)]

        app._trim_history(history)

        assert len(history) == 200

    def test_short_history_passes_through_unchanged(self):
        history = [
            {"role": "user", "content": "Do you know Playwright?"},
            {"role": "assistant", "content": "I do."},
        ]

        assert app._trim_history(history) == history

    def test_empty_history_is_handled(self):
        assert app._trim_history([]) == []
        assert app._trim_history(None) == []

    def test_trimmed_history_is_what_reaches_the_model(self, monkeypatch):
        captured: dict = {}
        _capture_create_kwargs(monkeypatch, captured)
        history = [{"role": "user", "content": f"q{i}"} for i in range(200)]

        list(app.chat("And now?", history))

        # system prompt + trimmed history + the new user message
        assert len(captured["messages"]) == 1 + app.MAX_HISTORY_MESSAGES + 1


class TestResponseTokenCap:
    def test_completion_is_bounded(self, monkeypatch):
        captured: dict = {}
        _capture_create_kwargs(monkeypatch, captured)

        list(app.chat("Tell me about your work.", []))

        assert captured["max_completion_tokens"] == app.MAX_RESPONSE_TOKENS


class TestPushFloodControl:
    def test_unknown_question_is_truncated_before_pushing(self, recorded_pushes):
        tools.record_unknown_question("Why? " * 500)

        assert len(recorded_pushes) == 1
        assert len(recorded_pushes[0]) < 500
        assert "…" in recorded_pushes[0]

    def test_repeated_unknown_questions_push_once_per_window(self, recorded_pushes):
        for i in range(10):
            tools.record_unknown_question(f"Obscure question {i}?")

        # A visitor hammering the twin must not turn into ten lock-screen pushes.
        assert len(recorded_pushes) == 1

    def test_unknown_question_reports_failure_honestly(self, monkeypatch):
        def raise_error(*args, **kwargs):
            raise tools.requests.RequestException("pushover is down")

        monkeypatch.setattr("tools.push", raise_error)

        result = tools.record_unknown_question("What year did Seyi join Google?")

        assert result == {"recorded": False, "reason": "notification service unavailable"}

    def test_unanswered_backstop_is_truncated_and_rate_limited(self, recorded_pushes):
        for _ in range(5):
            tools.notify_unanswered_question("A very long question. " * 200)

        assert len(recorded_pushes) == 1
        assert len(recorded_pushes[0]) < 500

    def test_backstop_and_tool_paths_use_separate_windows(self, recorded_pushes):
        # They report different things; one must not silence the other.
        tools.record_unknown_question("Do you know COBOL?")
        tools.notify_unanswered_question("Do you know COBOL?")

        assert len(recorded_pushes) == 2

    def test_contact_capture_notes_are_truncated(self, recorded_pushes):
        tools.record_user_details(
            email="recruiter@example.com",
            name="R" * 400,
            notes="N" * 4_000,
        )

        assert len(recorded_pushes) == 1
        assert len(recorded_pushes[0]) < 1_024  # Pushover's own message ceiling

    def test_contact_capture_is_never_rate_limited(self, recorded_pushes):
        """A genuine recruiter lead must never be dropped, unlike unknown questions."""
        for i in range(5):
            tools.record_user_details(email=f"recruiter{i}@example.com")

        assert len(recorded_pushes) == 5
