import app
from tests.fakes import FakeStream, make_chunk, make_tool_call_delta


def _set_stream_sequence(monkeypatch, streams):
    """Make `openai.chat.completions.create` return each of `streams` in order,
    one per tool-call round."""
    calls = iter(streams)
    monkeypatch.setattr(
        app.openai.chat.completions, "create", lambda *a, **k: next(calls)
    )


def test_text_accumulates_progressively(monkeypatch):
    chunks = [
        make_chunk(content="Seyi "),
        make_chunk(content="has "),
        make_chunk(content="led QA teams."),
        make_chunk(finish_reason="stop"),
    ]
    _set_stream_sequence(monkeypatch, [FakeStream(chunks)])

    yielded = list(app.chat("What has Seyi led?", []))

    # First yield is the purposeful status, not empty content.
    assert yielded[0] == app.THINKING_STATUS
    # Each subsequent yield is a strictly longer prefix of the final text.
    text_yields = yielded[1:]
    assert text_yields == ["Seyi ", "Seyi has ", "Seyi has led QA teams."]
    assert text_yields[-1] == "Seyi has led QA teams."


def test_fragmented_tool_call_json_reassembles(monkeypatch):
    """A tool call's id/name/arguments can each arrive split across many chunks --
    the accumulator must key by index and concatenate, not assume one chunk = one call."""
    round1_chunks = [
        make_chunk(
            tool_calls=[
                make_tool_call_delta(0, id="call_1", name="record_unknown_question")
            ]
        ),
        make_chunk(tool_calls=[make_tool_call_delta(0, arguments='{"quest')]),
        make_chunk(tool_calls=[make_tool_call_delta(0, arguments='ion": "Wh')]),
        make_chunk(
            tool_calls=[make_tool_call_delta(0, arguments='at year did Seyi join?"}')]
        ),
        make_chunk(finish_reason="tool_calls"),
    ]
    round2_chunks = [
        make_chunk(content="I couldn't find that, but I've noted the question."),
        make_chunk(finish_reason="stop"),
    ]
    _set_stream_sequence(
        monkeypatch, [FakeStream(round1_chunks), FakeStream(round2_chunks)]
    )

    recorded = {}

    def fake_push(text):
        recorded["text"] = text

    monkeypatch.setattr("tools.push", fake_push)

    final = list(app.chat("What year did Seyi join?", []))[-1]

    assert "What year did Seyi join?" in recorded["text"]
    assert final == "I couldn't find that, but I've noted the question."


def test_multiple_tool_calls_in_one_round_both_execute(monkeypatch):
    round1_chunks = [
        make_chunk(
            tool_calls=[
                make_tool_call_delta(
                    0, id="call_1", name="record_unknown_question", arguments=""
                ),
                make_tool_call_delta(
                    1, id="call_2", name="record_user_details", arguments=""
                ),
            ]
        ),
        make_chunk(
            tool_calls=[make_tool_call_delta(0, arguments='{"question": "Q1"}')]
        ),
        make_chunk(
            tool_calls=[make_tool_call_delta(1, arguments='{"email": "a@b.com"}')]
        ),
        make_chunk(finish_reason="tool_calls"),
    ]
    round2_chunks = [make_chunk(content="Done.", finish_reason="stop")]
    _set_stream_sequence(
        monkeypatch, [FakeStream(round1_chunks), FakeStream(round2_chunks)]
    )

    pushed = []
    monkeypatch.setattr("tools.push", lambda text: pushed.append(text))

    final = list(app.chat("hi", []))[-1]

    assert final == "Done."
    assert len(pushed) == 2
    assert any("Q1" in text for text in pushed)
    assert any("a@b.com" in text for text in pushed)


def test_tool_call_round_limit_is_capped(monkeypatch):
    """Every round finishes with finish_reason=tool_calls -- chat() must give up
    after MAX_TOOL_ROUNDS rather than looping forever."""
    one_round = [
        make_chunk(
            tool_calls=[
                make_tool_call_delta(
                    0,
                    id="call_1",
                    name="record_unknown_question",
                    arguments='{"question": "Q"}',
                )
            ]
        ),
        make_chunk(finish_reason="tool_calls"),
    ]
    streams = [FakeStream(one_round) for _ in range(app.MAX_TOOL_ROUNDS)]
    _set_stream_sequence(monkeypatch, streams)
    monkeypatch.setattr("tools.push", lambda text: None)

    calls = {"n": 0}
    real_create = app.openai.chat.completions.create

    def counting_create(*a, **k):
        calls["n"] += 1
        return real_create(*a, **k)

    monkeypatch.setattr(app.openai.chat.completions, "create", counting_create)

    final = list(app.chat("hi", []))[-1]

    assert final == app.FRIENDLY_ERROR_MESSAGE
    assert calls["n"] == app.MAX_TOOL_ROUNDS


def test_empty_final_round_yields_friendly_message_not_thinking_status(monkeypatch):
    """A round can finish with no tool call and no content at all. The only prior
    yield is THINKING_STATUS, which Gradio would otherwise persist as that turn's
    assistant history entry -- regression test for the bug fixed in Phase 3."""
    empty_round = [make_chunk(finish_reason="stop")]
    _set_stream_sequence(monkeypatch, [FakeStream(empty_round)])

    yielded = list(app.chat("hi", []))

    assert yielded[0] == app.THINKING_STATUS
    assert yielded[-1] == app.FRIENDLY_ERROR_MESSAGE
    assert app.THINKING_STATUS not in yielded[1:]
