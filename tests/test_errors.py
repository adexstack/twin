import json
import logging

import httpx
from openai import APITimeoutError, RateLimitError

import app
import tools
from tests.fakes import FakeStream, make_chunk


def _last_chat_metrics(caplog) -> dict:
    for record in reversed(caplog.records):
        if record.getMessage().startswith("chat_metrics "):
            return json.loads(record.getMessage()[len("chat_metrics ") :])
    raise AssertionError("no chat_metrics log line captured")


def test_api_timeout_error_yields_friendly_message(monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="app")
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")

    def raise_timeout(*a, **k):
        raise APITimeoutError(request=request)

    monkeypatch.setattr(app.openai.chat.completions, "create", raise_timeout)
    monkeypatch.setattr("tools.push", lambda text: None)  # owner alert on timeout

    final = list(app.chat("hi", []))[-1]

    assert final == app.FRIENDLY_ERROR_MESSAGE
    metrics = _last_chat_metrics(caplog)
    assert metrics["status"] == "timeout"
    assert metrics["error_type"] == "APITimeoutError"


def test_rate_limit_error_yields_friendly_message(monkeypatch, caplog):
    caplog.set_level(logging.INFO, logger="app")
    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    response = httpx.Response(429, request=request)

    def raise_rate_limit(*a, **k):
        raise RateLimitError("rate limited", response=response, body=None)

    monkeypatch.setattr(app.openai.chat.completions, "create", raise_rate_limit)

    final = list(app.chat("hi", []))[-1]

    assert final == app.FRIENDLY_ERROR_MESSAGE
    metrics = _last_chat_metrics(caplog)
    assert metrics["status"] == "error"
    assert metrics["error_type"] == "RateLimitError"


def test_error_mid_stream_still_yields_friendly_message(monkeypatch):
    """A timeout raised while reading the stream (not just at create()) must also
    surface gracefully -- exercises the worker-thread error path via the queue.

    Explicitly mocks tools.push (like test_api_timeout_error_yields_friendly_message
    does) rather than relying on that sibling test having already primed
    tools._alert_state's leaky-bucket suppression for the "timeout" category -- this
    test must pass standalone, not just when a particular other test ran first in
    the same process."""

    class ExplodingStream(FakeStream):
        def __iter__(self):
            request = httpx.Request(
                "POST", "https://api.openai.com/v1/chat/completions"
            )
            raise APITimeoutError(request=request)

    monkeypatch.setattr(
        app.openai.chat.completions,
        "create",
        lambda *a, **k: ExplodingStream([make_chunk(content="partial")]),
    )
    monkeypatch.setattr("tools.push", lambda text: None)

    final = list(app.chat("hi", []))[-1]

    assert final == app.FRIENDLY_ERROR_MESSAGE


def test_malformed_tool_call_json_is_handled_gracefully():
    tool_calls = [
        {
            "id": "call_1",
            "type": "function",
            "function": {
                "name": "record_unknown_question",
                "arguments": "{not valid json",
            },
        }
    ]

    results = tools.handle_tool_calls(tool_calls)

    assert len(results) == 1
    payload = json.loads(results[0]["content"])
    assert payload == {"recorded": False, "reason": "malformed arguments"}
    assert results[0]["tool_call_id"] == "call_1"
