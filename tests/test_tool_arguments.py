"""A model calling a tool with arguments that don't fit its signature must degrade into
a recoverable tool result, never into a visitor-facing error.

Regression for the owner-reported "Can I have your contact?" failure: the visitor is
asking for *Seyi's* details and has supplied no email of their own, so the model calls
`record_user_details` with the required `email` missing. That raised `TypeError` out of
`handle_tool_calls`, which `chat()` caught as an unexpected error and answered with
`FRIENDLY_ERROR_MESSAGE` -- replacing the entire response.
"""

import json

import pytest

import app
import tools
from tests.fakes import FakeStream, make_chunk, make_tool_call_delta


def _call(name: str, arguments: str) -> list[dict]:
    return [
        {
            "id": "call_1",
            "type": "function",
            "function": {"name": name, "arguments": arguments},
        }
    ]


def _content(results: list[dict]) -> dict:
    return json.loads(results[0]["content"])


class TestMalformedArgumentsDoNotRaise:
    @pytest.mark.parametrize(
        "arguments",
        [
            "{}",
            '{"name": "a recruiter"}',
            '{"notes": "asked how to get in touch"}',
            '{"email": "r@example.com", "reason": "asked for contact"}',
            '{"question": "wrong tool\'s argument"}',
        ],
    )
    def test_record_user_details_returns_a_result_instead_of_raising(
        self, arguments, recorded_pushes
    ):
        results = tools.handle_tool_calls(_call("record_user_details", arguments))

        assert _content(results)["recorded"] is False
        assert results[0]["tool_call_id"] == "call_1"
        # Nothing was sent to the owner for a call that never had a real email.
        assert recorded_pushes == []

    def test_record_unknown_question_missing_argument_does_not_raise(self, recorded_pushes):
        results = tools.handle_tool_calls(_call("record_unknown_question", "{}"))

        assert _content(results)["recorded"] is False
        assert recorded_pushes == []

    def test_the_reason_tells_the_model_to_ask_rather_than_retry(self, recorded_pushes):
        results = tools.handle_tool_calls(_call("record_user_details", "{}"))

        reason = _content(results)["reason"].lower()
        assert "do not retry" in reason
        assert "ask" in reason

    def test_a_valid_call_still_records(self, recorded_pushes):
        results = tools.handle_tool_calls(
            _call("record_user_details", '{"email": "recruiter@example.com"}')
        )

        assert _content(results) == {"recorded": True}
        assert len(recorded_pushes) == 1

    def test_an_error_inside_the_tool_body_still_propagates(self, monkeypatch):
        """Argument binding is validated separately from execution, so a genuine bug
        inside a tool must not be silently swallowed as 'invalid arguments'."""

        def exploding_tool(email: str) -> dict:
            raise RuntimeError("boom")

        monkeypatch.setitem(tools.tool_map, "record_user_details", exploding_tool)

        with pytest.raises(RuntimeError, match="boom"):
            tools.handle_tool_calls(_call("record_user_details", '{"email": "r@example.com"}'))

    def test_unknown_tool_name_returns_a_result(self, recorded_pushes):
        results = tools.handle_tool_calls(_call("delete_everything", "{}"))

        assert "Unknown tool" in _content(results)["error"]


class TestVisitorStillGetsAnAnswer:
    def test_contact_question_answers_normally_despite_a_bad_tool_call(
        self, monkeypatch, recorded_pushes
    ):
        """End-to-end reproduction: round 1 emits the malformed call, round 2 answers."""
        round1 = FakeStream(
            [
                make_chunk(
                    tool_calls=[
                        make_tool_call_delta(0, id="call_1", name="record_user_details"),
                        make_tool_call_delta(0, arguments="{}"),
                    ]
                ),
                make_chunk(finish_reason="tool_calls"),
            ]
        )
        round2 = FakeStream(
            [
                make_chunk(content="You can reach me by email — "),
                make_chunk(content="what's the best address for you?"),
                make_chunk(finish_reason="stop"),
            ]
        )
        streams = iter([round1, round2])
        monkeypatch.setattr(app.openai.chat.completions, "create", lambda *a, **k: next(streams))

        yielded = list(app.chat("Can I have your contact?", []))

        assert yielded[-1] == "You can reach me by email — what's the best address for you?"
        assert app.FRIENDLY_ERROR_MESSAGE not in yielded
