import time

# Captured before importing context (which parses the PDF at import time) so the
# cold-start metric below includes that cost rather than silently excluding it.
PROCESS_START_TIME = time.monotonic()

import json
import logging
import queue
import threading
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
from tools import tools, handle_tool_calls, send_rate_limited_alert
from styles import CSS, JS, EXAMPLES
from dotenv import load_dotenv
import gradio as gr

load_dotenv(override=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

MODEL_NAME = "gpt-5.4-mini"
MAX_TOOL_ROUNDS = 3
THINKING_STATUS = "Seyi's AI twin is reviewing your question…"

# (seconds since request start, message) — only fires while no content has been yielded
# yet; once real tokens start streaming, perceived latency is already solved.
STATUS_ESCALATIONS = [
    (5.0, "This is taking a little longer than usual."),
    (15.0, "Still working — thanks for your patience."),
]
HARD_STOP_SECONDS = 35.0
# Render cold starts add real latency before the model even begins; relax the
# visitor-facing hard stop and the TTFT owner alert (not the total-response alert,
# which already tolerates slow responses) so a cold start doesn't false-trigger either.
COLD_START_GRACE_SECONDS = 15.0
TTFT_ALERT_SECONDS = 10.0
TOTAL_ALERT_SECONDS = 30.0

FRIENDLY_ERROR_MESSAGE = (
    "Sorry, I'm having trouble responding right now. Please try again in a moment."
)
HARD_STOP_MESSAGE = (
    "This response is taking longer than expected. Please try again in a moment, or "
    "leave your contact details and Seyi can follow up directly."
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


def _pump_stream(stream_cm, chunk_queue: "queue.Queue", stop_event: threading.Event) -> None:
    """Reads one round's stream on a background thread and relays it through a queue.

    A plain `for chunk in stream` blocks on the socket read with no way to interrupt it
    on a schedule — this lets the main generator poll with a timeout instead, so it can
    yield visitor status updates (or hard-stop) even while the model stays silent.
    """
    try:
        with stream_cm as stream:
            chunk_queue.put(("stream", stream))
            for chunk in stream:
                if stop_event.is_set():
                    break
                chunk_queue.put(("chunk", chunk))
            chunk_queue.put(("end", None))
    except Exception as exc:  # relayed to chat()'s existing except clauses, not raised here
        chunk_queue.put(("error", exc))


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
        "status_escalations": [],
    }
    first_token_time = None

    # Cold starts add real latency before the model even begins — relax the
    # visitor-facing hard stop so a cold start doesn't strand the visitor early.
    hard_stop_seconds = HARD_STOP_SECONDS + (COLD_START_GRACE_SECONDS if is_cold_start else 0.0)
    escalation_stage = 0

    messages = system + history + [{"role": "user", "content": message}]
    yield THINKING_STATUS
    accumulated_text = ""
    try:
        for _round_num in range(MAX_TOOL_ROUNDS):
            round_start = time.monotonic()
            tool_buffers: dict[int, _ToolCallBuffer] = {}
            round_text = ""
            finish_reason = None

            stream_cm = openai.chat.completions.create(
                model=MODEL_NAME, messages=messages, tools=tools, stream=True
            )
            chunk_queue: queue.Queue = queue.Queue()
            stop_event = threading.Event()
            worker = threading.Thread(
                target=_pump_stream, args=(stream_cm, chunk_queue, stop_event), daemon=True
            )
            worker.start()
            live_stream = None

            while True:
                elapsed = time.monotonic() - request_start

                if not accumulated_text and elapsed >= hard_stop_seconds:
                    stop_event.set()
                    if live_stream is not None:
                        try:
                            live_stream.close()
                        except Exception as exc:  # best-effort — a blocked socket read may not unblock immediately
                            logger.debug("Best-effort stream close after hard stop failed: %s", exc)
                    metrics["status"] = "hard_stop"
                    yield HARD_STOP_MESSAGE
                    return

                if accumulated_text:
                    poll_timeout = 60.0  # no more escalation needed once content is flowing
                else:
                    next_deadline = hard_stop_seconds
                    if escalation_stage < len(STATUS_ESCALATIONS):
                        next_deadline = min(next_deadline, STATUS_ESCALATIONS[escalation_stage][0])
                    poll_timeout = max(0.05, next_deadline - elapsed)

                try:
                    kind, payload = chunk_queue.get(timeout=poll_timeout)
                except queue.Empty:
                    if not accumulated_text:
                        elapsed = time.monotonic() - request_start
                        while (
                            escalation_stage < len(STATUS_ESCALATIONS)
                            and elapsed >= STATUS_ESCALATIONS[escalation_stage][0]
                        ):
                            yield STATUS_ESCALATIONS[escalation_stage][1]
                            metrics["status_escalations"].append(STATUS_ESCALATIONS[escalation_stage][0])
                            escalation_stage += 1
                    continue

                if kind == "stream":
                    live_stream = payload
                    continue
                if kind == "error":
                    raise payload
                if kind == "end":
                    break

                chunk = payload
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

            worker.join(timeout=1.0)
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
        send_rate_limited_alert("timeout", f"Digital twin: OpenAI request timed out ({type(exc).__name__})")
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

        ttft_alert_threshold_ms = (
            TTFT_ALERT_SECONDS + (COLD_START_GRACE_SECONDS if is_cold_start else 0.0)
        ) * 1000
        if (
            metrics["time_to_first_token_ms"] is not None
            and metrics["time_to_first_token_ms"] >= ttft_alert_threshold_ms
        ):
            send_rate_limited_alert(
                "slow_ttft",
                f"Digital twin: slow time-to-first-token ({metrics['time_to_first_token_ms'] / 1000:.1f}s)",
            )
        if metrics["total_time_ms"] >= TOTAL_ALERT_SECONDS * 1000:
            send_rate_limited_alert(
                "slow_total",
                f"Digital twin: slow response ({metrics['total_time_ms'] / 1000:.1f}s total)",
            )

        logger.info("chat_metrics %s", json.dumps(metrics))


HEADER_MARKDOWN = """
# Meet Seyi's Career AI

<p class="twin-subtitle">Explore Seyi Adedokun's quality engineering, test automation, leadership, and applied AI experience.</p>
<p class="twin-role-line">Seyi Adedokun — Principal Quality Engineer / Senior SDET | AI/LLM Testing &amp; RAG Evaluation</p>
<p class="twin-disclosure">This assistant represents Seyi using information from his professional profile. It is an AI, not Seyi personally.</p>
""".strip()

EXPERTISE_CHIPS_HTML = "".join(
    f'<span class="twin-chip">{label}</span>'
    for label in ("Quality Engineering", "Automation", "AI Evaluation", "Test Leadership")
)

EMPTY_CHAT_PLACEHOLDER = (
    "Hi, I'm Seyi's career AI. Ask me about his quality engineering leadership, "
    "automation experience, AI testing work, or current opportunities."
)
INPUT_PLACEHOLDER = "Ask about Seyi's experience, skills, leadership, or availability…"

PRIVACY_NOTE_MARKDOWN = (
    'If you share your email to arrange a follow-up, it is sent directly to Seyi '
    "via a private notification for that purpose only — it is not stored publicly "
    "or used for anything else."
)

FOOTER_MARKDOWN = """
<p class="twin-footer">
  <a href="https://www.linkedin.com/in/seyi-a-006a90166" target="_blank" rel="noopener noreferrer">LinkedIn</a>
  <a href="https://github.com/adexstack" target="_blank" rel="noopener noreferrer">GitHub</a>
</p>
""".strip()

if __name__ == "__main__":
    with gr.Blocks(title="Meet Seyi's Career AI") as demo:
        with gr.Column(elem_id="twin-app"):
            gr.Markdown(HEADER_MARKDOWN, sanitize_html=False)
            gr.HTML(EXPERTISE_CHIPS_HTML, elem_id="twin-chips")
            gr.ChatInterface(
                chat,
                examples=EXAMPLES,
                chatbot=gr.Chatbot(
                    elem_id="twin-chatbot",
                    show_label=False,
                    placeholder=EMPTY_CHAT_PLACEHOLDER,
                ),
                textbox=gr.Textbox(
                    elem_id="twin-textbox",
                    placeholder=INPUT_PLACEHOLDER,
                    submit_btn="Ask Seyi's AI",
                ),
            )
            gr.Markdown(
                PRIVACY_NOTE_MARKDOWN, elem_classes=["twin-privacy-note"], sanitize_html=False
            )
            gr.Markdown(FOOTER_MARKDOWN, sanitize_html=False)

    demo.launch(css=CSS, js=JS, theme=gr.themes.Base())
