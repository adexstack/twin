import time

# Captured before importing context (which parses the PDF at import time) so the
# cold-start metric below includes that cost rather than silently excluding it.
PROCESS_START_TIME = time.monotonic()

import json
import logging
import queue
import threading
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field

import gradio as gr
import httpx
from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAI,
    RateLimitError,
)

from context import TWIN_SYSTEM_PROMPT
from styles import CSS, EXAMPLES, JS
from tools import (
    handle_tool_calls,
    notify_unanswered_question,
    send_rate_limited_alert,
    tools,
)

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

# Backstop for when the model answers "I don't know" in prose but skips the
# `record_unknown_question` tool — the owner would otherwise never hear about the gap.
# Matched against the answer with curly apostrophes folded to straight, since the model
# emits U+2019 and a literal "doesn't" check would miss every real case.
#
# Two families of phrasing. The first-person ones are what the twin actually says now that
# it answers in Seyi's own voice; the document-referencing ones are what it used to say and
# are kept as a regression net — if the persona ever slips back, the owner still gets told.
UNANSWERED_PHRASES = (
    # First-person voice (current)
    "haven't worked directly with",
    "have not worked directly with",
    "haven't worked with",
    "have not worked with",
    # Observed live: the model says "haven't worked hands-on with", which the plain
    # "haven't worked with" substring misses because of the intervening words.
    "haven't worked hands-on",
    "have not worked hands-on",
    "haven't had hands-on",
    "have not had hands-on",
    "not one of my core specialisms",
    "not one of my specialisms",
    "my closest relevant experience",
    "rather confirm that detail",
    "prefer to confirm that detail",
    "haven't had the chance to work",
    "isn't something i've worked",
    "not something i've worked",
    "i don't know",
    # Document-referencing voice (pre-persona-change; kept as a regression net)
    "doesn't specify",
    "does not specify",
    "isn't specified",
    "is not specified",
    "isn't mentioned",
    "is not mentioned",
    "doesn't mention",
    "does not mention",
    "don't have information",
    "don't have that information",
    "no information about",
)


def _looks_unanswered(answer: str) -> bool:
    normalised = answer.replace("’", "'").lower()
    return any(phrase in normalised for phrase in UNANSWERED_PHRASES)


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
    # Empty history == first message of a visitor's session. Clearing the chat or
    # refreshing the page also resets it, so this counts those as new sessions too.
    is_new_session = not history
    called_tool_names: set[str] = set()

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
                        # Best-effort: a blocked socket read may not unblock immediately.
                        except Exception as exc:
                            logger.debug("Stream close after hard stop failed: %s", exc)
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
                            metrics["status_escalations"].append(
                                STATUS_ESCALATIONS[escalation_stage][0]
                            )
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
            called_tool_names.update(call["function"]["name"] for call in tool_calls)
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
        send_rate_limited_alert(
            "timeout", f"Digital twin: OpenAI request timed out ({type(exc).__name__})"
        )
    except (APIConnectionError, RateLimitError, APIStatusError) as exc:
        metrics["status"] = "error"
        metrics["error_type"] = type(exc).__name__
        logger.error("OpenAI request failed: %s", exc)
        yield FRIENDLY_ERROR_MESSAGE
    except Exception as exc:
        metrics["status"] = "error"
        metrics["error_type"] = type(exc).__name__
        logger.exception("Unexpected error in chat(): %s", exc)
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
            ttft_seconds = metrics["time_to_first_token_ms"] / 1000
            send_rate_limited_alert(
                "slow_ttft",
                f"Digital twin: slow time-to-first-token ({ttft_seconds:.1f}s)",
            )
        if metrics["total_time_ms"] >= TOTAL_ALERT_SECONDS * 1000:
            send_rate_limited_alert(
                "slow_total",
                f"Digital twin: slow response ({metrics['total_time_ms'] / 1000:.1f}s total)",
            )

        # Both notifications below live in `finally`, after every yield, for the same
        # reason the alerts above do: a slow Pushover call must not delay the visitor's
        # response (see docs/DECISIONS.md, Phase 5).
        if is_new_session:
            send_rate_limited_alert("session_start", "Digital twin: new chat session started")

        # Only scan a real answer — the friendly-error and hard-stop texts are ours, not
        # the model's, and must never be mistaken for the twin declining to answer.
        if (
            metrics["status"] == "success"
            and "record_unknown_question" not in called_tool_names
            and _looks_unanswered(accumulated_text)
        ):
            notify_unanswered_question(message)

        logger.info("chat_metrics %s", json.dumps(metrics))


# The old subtitle ("Explore Seyi Adedokun's quality engineering, test automation,
# leadership, and applied AI experience") was dropped rather than reworded — the
# expertise chips directly below say the same four things more compactly.
HEADER_MARKDOWN = """
# Ask Seyi — Interactive AI Career Portfolio

<p class="twin-role-line">Explore Seyi’s expertise in AI quality, LLM evaluation, agentic testing, automation and financial crime technology</p>
<p class="twin-disclosure">An AI representative, not Seyi himself.</p>
""".strip()

EXPERTISE_CHIPS_HTML = "".join(
    f'<span class="twin-chip">{label}</span>'
    for label in ("Quality Engineering", "Automation", "AI Evaluation", "Test Leadership")
)

EMPTY_CHAT_PLACEHOLDER = (
    "Ask me about my leadership, automation and AI testing experience, "
    "or the roles I'm considering."
)
INPUT_PLACEHOLDER = "Ask a question about Seyi's career…"

PRIVACY_NOTE_MARKDOWN = "Share your email and it goes straight to Seyi — nothing stored or shared."

# Inline SVG rather than an icon font or CDN: no new dependency, and nothing to fetch at
# runtime. `aria-label` plus <title> keep the links usable once the visible text is gone.
_LINKEDIN_PATH = (
    "M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.13 1.45-2.13 2.94v5.67"
    "H9.35V9h3.41v1.56h.05c.48-.9 1.63-1.85 3.36-1.85 3.6 0 4.27 2.37 4.27 5.45v6.29z"
    "M5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.55V9h3.57v11.45z"
    "M22.22 0H1.77C.79 0 0 .77 0 1.72v20.56C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.72"
    "V1.72C24 .77 23.2 0 22.22 0z"
)
_GITHUB_PATH = (
    "M12 .3a12 12 0 0 0-3.79 23.4c.6.1.82-.26.82-.58l-.01-2.05c-3.34.72-4.04-1.61-4.04-1.61"
    "-.55-1.39-1.34-1.76-1.34-1.76-1.09-.75.08-.73.08-.73 1.2.08 1.84 1.24 1.84 1.24 1.07 1.83"
    " 2.81 1.3 3.5.99.1-.78.42-1.3.76-1.6-2.67-.3-5.47-1.33-5.47-5.93 0-1.31.47-2.38 1.24-3.22"
    "-.14-.3-.54-1.52.1-3.18 0 0 1-.32 3.3 1.23a11.5 11.5 0 0 1 6 0c2.28-1.55 3.29-1.23 3.29-1.23"
    ".64 1.66.24 2.88.12 3.18a4.65 4.65 0 0 1 1.23 3.22c0 4.61-2.8 5.63-5.48 5.92"
    ".43.37.81 1.1.81 2.22"
    "l-.01 3.29c0 .32.21.69.82.57A12 12 0 0 0 12 .3z"
)

_FOOTER_LINKS = (
    ("LinkedIn", "https://www.linkedin.com/in/seyi-a-006a90166", _LINKEDIN_PATH),
    ("GitHub", "https://github.com/adexstack", _GITHUB_PATH),
)


def _footer_link(name: str, href: str, path: str) -> str:
    return (
        f'<a href="{href}" target="_blank" rel="noopener noreferrer" '
        f'aria-label="Seyi Adedokun on {name}">'
        f'<svg viewBox="0 0 24 24" role="img" focusable="false">'
        f'<title>{name}</title><path d="{path}"/></svg></a>'
    )


FOOTER_HTML = '<p class="twin-footer">{}</p>'.format(
    "".join(_footer_link(*link) for link in _FOOTER_LINKS)
)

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
                    # Required explicitly: ChatInterface's own `stop_btn=True` default is
                    # discarded when a custom textbox is supplied, and gr.Textbox defaults
                    # it to False — which silently left visitors unable to cancel a slow
                    # response before the 35s hard stop.
                    stop_btn=True,
                ),
            )
            gr.Markdown(
                PRIVACY_NOTE_MARKDOWN, elem_classes=["twin-privacy-note"], sanitize_html=False
            )
            gr.HTML(FOOTER_HTML)

    demo.launch(css=CSS, js=JS, theme=gr.themes.Base())
