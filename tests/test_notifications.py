"""Phase 9 notification coverage: per-session alerts and the unanswered-question backstop.

Both fire from `chat()`'s `finally` block, after every yield, so draining the generator
is enough to trigger them.
"""

import app
from tests.fakes import FakeStream, make_chunk, make_tool_call_delta


def _set_stream_sequence(monkeypatch, streams):
    calls = iter(streams)
    monkeypatch.setattr(app.openai.chat.completions, "create", lambda *a, **k: next(calls))


def _answer(text):
    return FakeStream([make_chunk(content=text), make_chunk(finish_reason="stop")])


def _collect_pushes(monkeypatch):
    pushed = []
    monkeypatch.setattr("tools.push", lambda text: pushed.append(text))
    return pushed


# ---------- Session tracking ----------


def test_first_message_of_a_session_fires_a_session_alert(monkeypatch):
    _set_stream_sequence(monkeypatch, [_answer("Seyi led QA teams at Swift.")])
    pushed = _collect_pushes(monkeypatch)

    list(app.chat("What has Seyi led?", []))

    assert any("new chat session" in text for text in pushed)


def test_later_message_in_same_session_does_not_fire_a_session_alert(monkeypatch):
    _set_stream_sequence(monkeypatch, [_answer("He also led at K2 Integrity.")])
    pushed = _collect_pushes(monkeypatch)

    history = [
        {"role": "user", "content": "What has Seyi led?"},
        {"role": "assistant", "content": "Seyi led QA teams at Swift."},
    ]
    list(app.chat("And before that?", history))

    assert not any("new chat session" in text for text in pushed)


def test_burst_of_sessions_is_aggregated_not_pushed_individually(monkeypatch):
    """The leaky-bucket limiter must collapse a traffic spike into one push -- the
    suppressed count is what preserves the session tally."""
    _set_stream_sequence(monkeypatch, [_answer("Answer.") for _ in range(5)])
    pushed = _collect_pushes(monkeypatch)

    for _ in range(5):
        list(app.chat("hi", []))

    session_pushes = [text for text in pushed if "new chat session" in text]
    assert len(session_pushes) == 1


# ---------- Unanswered-question backstop ----------


def test_curly_apostrophe_answer_triggers_backstop(monkeypatch):
    """The model emits U+2019, not an ASCII apostrophe -- a naive "doesn't" match
    would miss every real occurrence of this."""
    _set_stream_sequence(monkeypatch, [_answer("The reference material doesn’t specify that.")])
    pushed = _collect_pushes(monkeypatch)

    list(app.chat("What car does Seyi drive?", []))

    assert any("What car does Seyi drive?" in text for text in pushed)


def test_backstop_does_not_double_push_when_tool_already_fired(monkeypatch):
    round1 = FakeStream(
        [
            make_chunk(
                tool_calls=[
                    make_tool_call_delta(
                        0,
                        id="call_1",
                        name="record_unknown_question",
                        arguments='{"question": "What car does Seyi drive?"}',
                    )
                ]
            ),
            make_chunk(finish_reason="tool_calls"),
        ]
    )
    round2 = _answer("His profile doesn’t specify that, but I noted the question.")
    _set_stream_sequence(monkeypatch, [round1, round2])
    pushed = _collect_pushes(monkeypatch)

    list(app.chat("What car does Seyi drive?", []))

    question_pushes = [text for text in pushed if "What car does Seyi drive?" in text]
    assert len(question_pushes) == 1


def test_normal_answer_does_not_trigger_backstop(monkeypatch):
    _set_stream_sequence(monkeypatch, [_answer("Seyi led a team of 3 at K2 Integrity.")])
    pushed = _collect_pushes(monkeypatch)

    list(app.chat("How big was Seyi's team?", []))

    assert not any("Unanswered" in text for text in pushed)


def test_friendly_error_message_does_not_trigger_backstop(monkeypatch):
    """FRIENDLY_ERROR_MESSAGE and HARD_STOP_MESSAGE are our strings, not the model's --
    an outage must not be reported to the owner as an unanswered question."""
    _set_stream_sequence(monkeypatch, [FakeStream([make_chunk(finish_reason="stop")])])
    pushed = _collect_pushes(monkeypatch)

    yielded = list(app.chat("anything", []))

    assert yielded[-1] == app.FRIENDLY_ERROR_MESSAGE
    assert not any("Unanswered" in text for text in pushed)


def test_looks_unanswered_matches_expected_phrasings():
    assert app._looks_unanswered("His profile doesn’t specify a salary.")
    assert app._looks_unanswered("That isn't mentioned in the material.")
    assert app._looks_unanswered("I don't know.")
    assert not app._looks_unanswered("Seyi specified the automation strategy at Swift.")
