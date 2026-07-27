import time

# Captured before importing context (which parses the PDF at import time) so the
# cold-start metric below includes that cost rather than silently excluding it.
PROCESS_START_TIME = time.monotonic()

import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Iterator

import httpx
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAI,
    RateLimitError,
)

from context import TWIN_SYSTEM_PROMPT
from tools import tools, handle_tool_calls
from styles import CSS, JS, EXAMPLES
from dotenv import load_dotenv
import gradio as gr

load_dotenv(override=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

MODEL_NAME = "gpt-5.4-mini"
MAX_TOOL_ROUNDS = 3
THINKING_STATUS = "Thinking…"

FRIENDLY_ERROR_MESSAGE = (
    "Sorry, I'm having trouble responding right now. Please try again in a moment."
)

openai = OpenAI(
    timeout=httpx.Timeout(timeout=40.0, connect=5.0, read=30.0, write=10.0),
    max_retries=1,
)

system = [{"role": "system", "content": TWIN_SYSTEM_PROMPT}]

# True only for the first request this process serves — the best in-process proxy
# for "this request paid Render's cold-start cost" available without external infra.
_served_first_request = False


@dataclass
class _ToolCallBuffer:
    id: str = ""
    name: str = ""
    arguments: str = field(default="")


def _accumulate_tool_call_deltas(buffers: dict[int, _ToolCallBuffer], deltas) -> None:
    """Merge one streamed chunk's tool-call fragments into the running buffers,
    keyed by index since name/arguments/id each arrive split across many chunks."""
    for delta in deltas:
        buf = buffers.setdefault(delta.index, _ToolCallBuffer())
        if delta.id:
            buf.id = delta.id
        if delta.function:
            if delta.function.name:
                buf.name = delta.function.name
            if delta.function.arguments:
                buf.arguments += delta.function.arguments


def _finalize_tool_calls(buffers: dict[int, _ToolCallBuffer]) -> list[dict]:
    return [
        {
            "id": buf.id,
            "type": "function",
            "function": {"name": buf.name, "arguments": buf.arguments},
        }
        for _, buf in sorted(buffers.items())
    ]


def chat(message: str, history: list[dict]) -> Iterator[str]:
    global _served_first_request
    request_start = time.monotonic()
    is_cold_start = not _served_first_request
    _served_first_request = True

    # Structured, PII-free per-request metrics — one line, logged in `finally` so it
    # fires on every exit path (success, round-limit fallback, exception, or the
    # generator being closed early on client disconnect).
    metrics = {
        "event": "chat_request",
        "request_id": uuid.uuid4().hex[:8],
        "model": MODEL_NAME,
        "is_cold_start": is_cold_start,
        "startup_duration_ms": (
            round((request_start - PROCESS_START_TIME) * 1000, 1) if is_cold_start else None
        ),
        "status": "incomplete",
        "error_type": None,
        "time_to_first_token_ms": None,
        "round_times_ms": [],
        "tool_time_ms": 0.0,
        "tool_call_count": 0,
    }
    first_token_time = None

    messages = system + history + [{"role": "user", "content": message}]
    yield THINKING_STATUS
    accumulated_text = ""
    try:
        for _round_num in range(MAX_TOOL_ROUNDS):
            round_start = time.monotonic()
            tool_buffers: dict[int, _ToolCallBuffer] = {}
            round_text = ""
            finish_reason = None
            with openai.chat.completions.create(
                model=MODEL_NAME, messages=messages, tools=tools, stream=True
            ) as stream:
                for chunk in stream:
                    if not chunk.choices:
                        continue
                    choice = chunk.choices[0]
                    delta = choice.delta
                    if delta.content:
                        if first_token_time is None:
                            first_token_time = time.monotonic()
                            metrics["time_to_first_token_ms"] = round(
                                (first_token_time - request_start) * 1000, 1
                            )
                        round_text += delta.content
                        accumulated_text += delta.content
                        yield accumulated_text
                    if delta.tool_calls:
                        _accumulate_tool_call_deltas(tool_buffers, delta.tool_calls)
                    if choice.finish_reason:
                        finish_reason = choice.finish_reason

            metrics["round_times_ms"].append(round((time.monotonic() - round_start) * 1000, 1))

            if finish_reason != "tool_calls":
                if accumulated_text:
                    metrics["status"] = "success"
                else:
                    # Model produced no content at all (e.g. silent finish after a
                    # tool round) — the only prior yield was THINKING_STATUS, which
                    # must never become the persisted assistant turn in history.
                    metrics["status"] = "error"
                    metrics["error_type"] = "empty_response"
                    yield FRIENDLY_ERROR_MESSAGE
                return

            tool_calls = _finalize_tool_calls(tool_buffers)
            metrics["tool_call_count"] += len(tool_calls)
            messages.append(
                {"role": "assistant", "content": round_text or None, "tool_calls": tool_calls}
            )
            tool_start = time.monotonic()
            messages.extend(handle_tool_calls(tool_calls))
            metrics["tool_time_ms"] += round((time.monotonic() - tool_start) * 1000, 1)

        metrics["status"] = "round_limit_exceeded"
        logger.warning("Tool-call round limit (%d) reached without a final answer", MAX_TOOL_ROUNDS)
        yield FRIENDLY_ERROR_MESSAGE
    except APITimeoutError as exc:
        metrics["status"] = "timeout"
        metrics["error_type"] = type(exc).__name__
        logger.error("OpenAI request timed out: %s", exc)
        yield FRIENDLY_ERROR_MESSAGE
    except (APIConnectionError, RateLimitError, APIStatusError) as exc:
        metrics["status"] = "error"
        metrics["error_type"] = type(exc).__name__
        logger.error("OpenAI request failed: %s", exc)
        yield FRIENDLY_ERROR_MESSAGE
    except Exception as exc:
        metrics["status"] = "error"
        metrics["error_type"] = type(exc).__name__
        logger.error("Unexpected error in chat(): %s", exc, exc_info=True)
        yield FRIENDLY_ERROR_MESSAGE
    finally:
        metrics["total_time_ms"] = round((time.monotonic() - request_start) * 1000, 1)
        logger.info("chat_metrics %s", json.dumps(metrics))


if __name__ == "__main__":
    gr.ChatInterface(
        chat,
        examples=EXAMPLES,
        title="Digital Twin",
        description="Talk to my AI twin about my career",
        chatbot=gr.Chatbot(show_label=False),
    ).launch(css=CSS, js=JS, theme=gr.themes.Base())
