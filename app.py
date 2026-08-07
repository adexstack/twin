import time

# Captured before importing context (which parses the PDF at import time) so the
# cold-start metric below includes that cost rather than silently excluding it.
PROCESS_START_TIME = time.monotonic()

import json
import logging
import os
import queue
import threading
import uuid
from collections.abc import Iterable, Iterator
from contextlib import AbstractContextManager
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
from openai.types.chat.chat_completion_chunk import ChoiceDeltaToolCall

import analytics
from context import TWIN_SYSTEM_PROMPT
from cv_routing import (
    CV_PROFILES,
    Classification,
    CVId,
    RoutingResult,
    classify_intent,
    confidence_band,
    friendly_download_path,
    other_cv_ids,
)
from styles import CSS, EXAMPLES, JS
from tools import (
    handle_tool_calls,
    notify_unanswered_question,
    send_rate_limited_alert,
    submit_contact_enquiry,
    tools,
)

load_dotenv(override=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

MODEL_NAME = os.getenv("TWIN_MODEL_NAME", "gpt-5.4-mini")
MAX_TOOL_ROUNDS = 3
THINKING_STATUS = "Seyi's AI twin is reviewing your question…"

# Cost and abuse ceilings. This is an unauthenticated public endpoint, and `history` is
# client-supplied — Gradio round-trips the chatbot value through the browser, so a
# scripted caller can post an arbitrarily long one. Without these, a single caller can
# drive unbounded OpenAI spend. Recruiter questions are short; these limits are far above
# any genuine use and exist only to bound the worst case.
MAX_MESSAGE_CHARS = 4_000
MAX_HISTORY_MESSAGES = 40
MAX_HISTORY_CHARS = 24_000
MAX_RESPONSE_TOKENS = 1_200
TRUNCATION_NOTICE = (
    "Sorry, that message is longer than I can take in one go. Could you shorten it, or "
    "paste just the most relevant part of the job description?"
)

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


def _trim_history(history: list[dict] | None) -> list[dict]:
    """Bound the client-supplied conversation history before it reaches the model.

    `history` arrives from the browser, so its length is attacker-controlled. Keep the
    most recent turns (the ones that carry context) and drop the oldest until both the
    message count and the total character budget are satisfied. Returns a new list; the
    caller's history is never mutated, so the visible chat transcript is unaffected.
    """
    if not history:
        return []

    trimmed = list(history[-MAX_HISTORY_MESSAGES:])
    total = sum(len(str(entry.get("content", ""))) for entry in trimmed)
    while trimmed and total > MAX_HISTORY_CHARS:
        total -= len(str(trimmed[0].get("content", "")))
        trimmed.pop(0)
    return trimmed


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


def _accumulate_tool_call_deltas(
    buffers: dict[int, _ToolCallBuffer], deltas: Iterable[ChoiceDeltaToolCall]
) -> None:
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


def _pump_stream(
    stream_cm: AbstractContextManager,
    chunk_queue: "queue.Queue[tuple[str, object]]",
    stop_event: threading.Event,
) -> None:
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
    # Reject oversized input before any billable work happens. Doing this ahead of the
    # metrics block keeps a rejected request out of the latency statistics entirely.
    if message and len(message) > MAX_MESSAGE_CHARS:
        logger.info(
            "chat_rejected %s",
            json.dumps({"reason": "message_too_long", "length": len(message)}),
        )
        yield TRUNCATION_NOTICE
        return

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

    messages = system + _trim_history(history) + [{"role": "user", "content": message}]
    yield THINKING_STATUS
    accumulated_text = ""
    try:
        for _round_num in range(MAX_TOOL_ROUNDS):
            round_start = time.monotonic()
            tool_buffers: dict[int, _ToolCallBuffer] = {}
            round_text = ""
            finish_reason = None

            stream_cm = openai.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=tools,
                stream=True,
                max_completion_tokens=MAX_RESPONSE_TOKENS,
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

<p class="twin-role-line">Explore Seyi’s expertise in AI quality, LLM evaluation, agentic
testing, automation and financial crime technology</p>
<p class="twin-disclosure">An AI representative, not Seyi himself.</p>
""".strip()

EXPERTISE_CHIPS_HTML = "".join(
    f'<span class="twin-chip">{label}</span>'
    for label in ("Quality Engineering", "Data Quality", "AI Evaluation", "Test Leadership")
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

# ---------------------------------------------------------------------------
# CV recommendation logic (docs/PLAN.md sections 4-9) — pure functions with no
# Gradio dependency, so recommendation *content* is unit testable without launching
# the UI. The Gradio wiring below only ever turns their output into component
# updates; it never re-derives a recommendation itself.
# ---------------------------------------------------------------------------

# Friendly-named copies computed once at import time (see cv_routing.friendly_download_path)
# so every download, in every panel, always serves the recruiter-facing filename.
DOWNLOAD_PATHS: dict[CVId, str] = {
    cv_id: str(friendly_download_path(cv_id.value)) for cv_id in CVId
}

# No signal strong enough to recommend either CV: docs/PLAN.md section 4 still calls for
# *a* default recommendation rather than refusing to answer. Bug 5 (owner-reported): a
# bare "Test Engineer" title fell through to this default and got the AI/LLM CV, when
# an unlabelled QE-track title should default to the Principal Quality Engineering CV.
DEFAULT_CV_ID = CVId.PRINCIPAL_QE_CV
LOW_CONFIDENCE_REASON = (
    "There wasn't enough detail here to identify a strong match, so this is Seyi's "
    "default recommendation. Both CVs are available below, or share a bit more detail "
    "about the role for a closer match."
)


def _build_recommendation(
    *,
    recommended: CVId,
    alternatives: tuple[CVId, ...],
    supporting_text: str,
    strengths: tuple[str, ...] = (),
) -> dict:
    reco_profile = CV_PROFILES[recommended]
    reason_parts = [supporting_text]
    if strengths:
        reason_parts.append("**Relevant strengths:** " + ", ".join(strengths))
    if alternatives:
        names = [CV_PROFILES[cv_id].display_name for cv_id in alternatives]
        listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
        remain = "remains" if len(names) == 1 else "remain"
        reason_parts.append(f"_{listed} {remain} available too._")
    return {
        "heading": f"**Recommended: {reco_profile.display_name}**",
        "reason": "\n\n".join(reason_parts),
        "recommended": recommended,
        "alternatives": alternatives,
    }


def explicit_selection(cv_id: CVId) -> dict:
    """A recruiter's explicit category pick always outranks inference (PLAN section 4)
    — this never touches the classifier."""
    profile = CV_PROFILES[cv_id]
    return {
        "step": "result",
        # An explicit pick carries no classifier confidence of its own; recorded as
        # maximal for analytics (docs/PLAN.md section 12) since it's a certain choice.
        "classification": cv_id.value,
        "confidence_band": "high",
        **_build_recommendation(
            recommended=cv_id,
            alternatives=other_cv_ids(cv_id),
            supporting_text=profile.supporting_text,
        ),
    }


def inferred_recommendation(result: RoutingResult) -> dict:
    if result.classification == Classification.UNKNOWN:
        return {
            "classification": Classification.UNKNOWN.value,
            "confidence_band": "low",
            **_build_recommendation(
                recommended=DEFAULT_CV_ID,
                alternatives=other_cv_ids(DEFAULT_CV_ID),
                supporting_text=LOW_CONFIDENCE_REASON,
            ),
        }
    return {
        "classification": result.classification.value,
        "confidence_band": confidence_band(result.confidence),
        **_build_recommendation(
            recommended=result.recommended,
            alternatives=result.alternatives,
            supporting_text=result.reason,
            strengths=tuple(term for terms in result.matched_terms.values() for term in terms),
        ),
    }


def _conversation_user_text(chat_history: list[dict] | None) -> str:
    if not chat_history:
        return ""
    return " ".join(
        turn["content"]
        for turn in chat_history
        if isinstance(turn, dict)
        and turn.get("role") == "user"
        and isinstance(turn.get("content"), str)
    )


def _last_user_message(chat_history: list[dict] | None) -> str:
    if not chat_history:
        return ""
    for turn in reversed(chat_history):
        if (
            isinstance(turn, dict)
            and turn.get("role") == "user"
            and isinstance(turn.get("content"), str)
        ):
            return turn["content"]
    return ""


def not_sure_selection(chat_history: list[dict] | None) -> dict:
    """PLAN section 5's "Not sure" flow: infer from the conversation so far, or ask a
    follow-up question when there isn't enough signal yet."""
    result = classify_intent(_conversation_user_text(chat_history))
    if result.classification == Classification.UNKNOWN:
        return {"step": "clarify"}
    return {"step": "result", **inferred_recommendation(result)}


def clarify_selection(clarify_text: str) -> dict:
    return {"step": "result", **inferred_recommendation(classify_intent(clarify_text or ""))}


def job_description_selection(jd_text: str) -> dict:
    return {"step": "result", **inferred_recommendation(classify_intent(jd_text or ""))}


def contextual_recommendation(chat_history: list[dict] | None) -> dict | None:
    """PLAN section 6's conversational intent inference: a lightweight, always-visible-
    alternative recommendation surfaced under the chat itself, entirely from our own
    deterministic classifier — the model is never asked to name a CV or file.

    Returns None when there is nothing to recommend on (no user message yet, or no
    routing signal in the latest one). Carries `step: "result"` so callers can pass the
    payload straight to `_download_context`/`_emit_cv_recommended`.
    """
    message = _last_user_message(chat_history)
    if not message:
        return None
    result = classify_intent(message)
    if result.classification == Classification.UNKNOWN:
        return None
    return {"step": "result", **inferred_recommendation(result)}


def _download_context(state: dict, source: str) -> dict:
    """Coarse metadata for a download-button click's analytics event (docs/PLAN.md
    section 12) — never the file path itself, only the controlled CV ids."""
    if state.get("step") != "result":
        return {}
    return {
        "recommended": state["recommended"].value,
        "alternatives": [cv_id.value for cv_id in state["alternatives"]],
        "source": source,
    }


def _emit_cv_recommended(state: dict, session_id: str, source: str) -> None:
    if state.get("step") != "result":
        return
    analytics.track_event(
        "cv_recommended",
        session_id=session_id,
        source=source,
        classification=state["classification"],
        confidence_band=state["confidence_band"],
        recommended_cv=state["recommended"].value,
        alternative_cvs=",".join(cv_id.value for cv_id in state["alternatives"]),
    )


CV_ROLE_QUESTION_MARKDOWN = "**Which type of role are you considering Seyi for?**"
CLARIFY_QUESTION_MARKDOWN = "**What role or skills are most important for this opportunity?**"
JD_PROMPT_MARKDOWN = (
    "**Hiring for a specific role? Paste the job description and I'll recommend the "
    "most relevant CV.**"
)
CONTACT_HEADING_MARKDOWN = "**Interested in discussing an opportunity? Contact Seyi**"


if __name__ == "__main__":
    with gr.Blocks(title="Meet Seyi's Career AI") as demo:
        with gr.Column(elem_id="twin-app"):
            # Analytics-only state (docs/PLAN.md section 12) — never rendered, never
            # part of the model's message list. `session_id_state`'s value is a fresh
            # per-browser-session id (its `lambda` default is re-evaluated per session,
            # not baked in once at app-build time).
            session_id_state = gr.State(value=lambda: uuid.uuid4().hex[:8])
            cv_download_context = gr.State({})
            reco_download_context = gr.State({})
            reco_last_analysed_state = gr.State("")

            gr.Markdown(HEADER_MARKDOWN, sanitize_html=False)

            with gr.Row(elem_id="twin-header-actions"):
                header_download_btn = gr.Button(
                    "Download CV", elem_id="twin-header-download", variant="primary"
                )
                header_contact_btn = gr.Button(
                    "Contact Seyi", elem_id="twin-header-contact", variant="secondary"
                )

            gr.HTML(EXPERTISE_CHIPS_HTML, elem_id="twin-chips")

            # ---------------- Download CV panel (PLAN section 5) ----------------
            with gr.Group(elem_id="twin-cv-panel", visible=False) as cv_panel_group:
                cv_close_btn = gr.Button(
                    "Close ✕", elem_id="twin-cv-close", size="sm", variant="secondary"
                )
                with gr.Column(elem_id="twin-cv-step-initial") as cv_step_initial:
                    gr.Markdown(CV_ROLE_QUESTION_MARKDOWN)
                    cv_pick_ai_llm = gr.Button(
                        "AI Quality / LLM Evaluation / Agentic AI", elem_id="twin-cv-pick-ai"
                    )
                    cv_pick_principal_qe = gr.Button(
                        "Principal Test Engineer / Test Lead / QA Leadership",
                        elem_id="twin-cv-pick-qe",
                    )
                    cv_pick_data_quality = gr.Button(
                        "Data Quality / Databricks / ETL Testing",
                        elem_id="twin-cv-pick-data",
                    )
                    cv_pick_not_sure = gr.Button(
                        "Not sure — recommend the best CV", elem_id="twin-cv-pick-unsure"
                    )
                    cv_pick_paste_jd = gr.Button(
                        "Paste a job description", elem_id="twin-cv-pick-jd"
                    )

                with gr.Column(elem_id="twin-cv-step-jd", visible=False) as cv_step_jd:
                    gr.Markdown(JD_PROMPT_MARKDOWN)
                    cv_jd_input = gr.Textbox(
                        lines=6, placeholder="Paste the job description here…", show_label=False
                    )
                    cv_jd_submit = gr.Button("Recommend a CV", elem_id="twin-cv-jd-submit")
                    cv_jd_back = gr.Button("Back", elem_id="twin-cv-jd-back", size="sm")

                with gr.Column(elem_id="twin-cv-step-clarify", visible=False) as cv_step_clarify:
                    gr.Markdown(CLARIFY_QUESTION_MARKDOWN)
                    cv_clarify_input = gr.Textbox(
                        lines=3,
                        placeholder=(
                            "e.g. Principal Test Engineer, or AI quality and RAG evaluation…"
                        ),
                        show_label=False,
                    )
                    cv_clarify_submit = gr.Button(
                        "Recommend a CV", elem_id="twin-cv-clarify-submit"
                    )
                    cv_clarify_back = gr.Button("Back", elem_id="twin-cv-clarify-back", size="sm")

                with gr.Column(elem_id="twin-cv-step-result", visible=False) as cv_step_result:
                    cv_result_heading = gr.Markdown()
                    cv_result_reason = gr.Markdown()
                    with gr.Row():
                        cv_download_recommended = gr.DownloadButton(variant="primary")
                        # One slot per non-recommended CV. Gradio components must be
                        # declared statically, so the count comes from the registry and
                        # unused slots are hidden rather than created on demand.
                        cv_download_alternatives = [
                            gr.DownloadButton(variant="secondary")
                            for _ in range(len(CV_PROFILES) - 1)
                        ]
                    cv_result_back = gr.Button(
                        "Start over", elem_id="twin-cv-result-back", size="sm"
                    )

            # ---------------- Contact Seyi panel (PLAN section 11) ----------------
            with gr.Group(elem_id="twin-contact-panel", visible=False) as contact_panel_group:
                contact_close_btn = gr.Button(
                    "Close ✕", elem_id="twin-contact-close", size="sm", variant="secondary"
                )
                gr.Markdown(CONTACT_HEADING_MARKDOWN)
                gr.HTML(
                    '<a href="https://www.linkedin.com/in/seyi-a-006a90166" target="_blank" '
                    'rel="noopener noreferrer" class="twin-contact-linkedin">'
                    "Message Seyi on LinkedIn instead ↗</a>"
                )
                gr.Markdown(PRIVACY_NOTE_MARKDOWN, elem_classes=["twin-privacy-note"])
                contact_name = gr.Textbox(label="Your name (optional)")
                contact_email = gr.Textbox(label="Your email")
                with gr.Row():
                    contact_role = gr.Textbox(label="Role title (optional)")
                    contact_company = gr.Textbox(label="Company (optional)")
                contact_jd = gr.Textbox(label="Job description (optional)", lines=3)
                contact_message = gr.Textbox(label="Message (optional)", lines=3)
                contact_submit_btn = gr.Button(
                    "Send to Seyi", elem_id="twin-contact-submit", variant="primary"
                )
                contact_status = gr.Markdown(visible=False)

            twin_chatbot = gr.Chatbot(
                elem_id="twin-chatbot",
                show_label=False,
                placeholder=EMPTY_CHAT_PLACEHOLDER,
            )
            gr.ChatInterface(
                chat,
                examples=EXAMPLES,
                chatbot=twin_chatbot,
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

            # ---------------- Contextual recommendation strip (PLAN section 6) -----
            with gr.Group(elem_id="twin-reco-panel", visible=False) as reco_panel_group:
                reco_heading = gr.Markdown()
                reco_reason = gr.Markdown()
                with gr.Row():
                    reco_download_primary = gr.DownloadButton(variant="primary")
                    reco_download_alts = [
                        gr.DownloadButton(variant="secondary") for _ in range(len(CV_PROFILES) - 1)
                    ]
                    reco_contact_btn = gr.Button("Contact Seyi", elem_id="twin-reco-contact")

            gr.Markdown(
                PRIVACY_NOTE_MARKDOWN, elem_classes=["twin-privacy-note"], sanitize_html=False
            )
            gr.HTML(FOOTER_HTML)

            # Invisible bridge targets only — styles.py's JS forwards real clicks on
            # the footer LinkedIn/GitHub anchors here, since a plain `gr.HTML` anchor
            # has no Gradio click event of its own to attach analytics to.
            linkedin_track_btn = gr.Button(visible=False, elem_id="twin-linkedin-track")
            github_track_btn = gr.Button(visible=False, elem_id="twin-github-track")

        # ---------------- Event wiring ----------------
        # Every handler below returns a plain positional tuple matching its `outputs=`
        # list exactly (via `_to_outputs`), never a bare dict — a dict keyed by
        # component only reliably propagated updates in this Gradio version when it
        # covered *every* declared output; smaller/partial dicts silently dropped some
        # keys client-side (found live: `close_cv_panel`'s single-key dict never hid
        # the panel, and `open_contact_panel`'s two-key dict only applied one of its
        # two updates). Positional tuples have no such ambiguity.
        #
        # Bug 3 (owner-reported): even with that fix, the Close button could still
        # visibly do nothing — confirmed live (server-side debug logging) that Python
        # computes and returns the correct `visible=False` update every time, but the
        # browser's queued SSE connection back to the client sometimes never delivers it
        # (network inspection showed `queue/data` intermittently failing while
        # `queue/join` kept succeeding). `js=` below hides/shows the panel on the client
        # the instant a button is clicked, independent of that round trip; the Python
        # handler still runs underneath as before. Each element is looked up
        # defensively (`if (el)`) since the very first open of a session happens before
        # Gradio has ever mounted the panel into the DOM.
        SHOW_CV_PANEL_JS = (
            "() => { const p = document.getElementById('twin-cv-panel'); "
            "if (p) p.style.display = 'flex'; "
            "const c = document.getElementById('twin-contact-panel'); "
            "if (c) c.style.display = 'none'; }"
        )
        HIDE_CV_PANEL_JS = (
            "() => { const p = document.getElementById('twin-cv-panel'); "
            "if (p) p.style.display = 'none'; }"
        )
        SHOW_CONTACT_PANEL_JS = (
            "() => { const c = document.getElementById('twin-contact-panel'); "
            "if (c) c.style.display = 'flex'; "
            "const p = document.getElementById('twin-cv-panel'); "
            "if (p) p.style.display = 'none'; }"
        )
        HIDE_CONTACT_PANEL_JS = (
            "() => { const c = document.getElementById('twin-contact-panel'); "
            "if (c) c.style.display = 'none'; }"
        )

        CV_PANEL_STATE_OUTPUTS = [
            cv_panel_group,
            contact_panel_group,
            cv_step_initial,
            cv_step_jd,
            cv_step_clarify,
            cv_step_result,
            cv_result_heading,
            cv_result_reason,
            cv_download_recommended,
            *cv_download_alternatives,
        ]

        def _to_outputs(
            components: list[gr.components.Component], partial: dict
        ) -> tuple[dict, ...]:
            return tuple(partial.get(component, gr.update()) for component in components)

        def _reset_cv_steps(extra: dict | None = None) -> dict:
            # `extra`'s keys are Gradio component objects, not strings — plain dict
            # update, never `**extra` (component keys would break kwarg unpacking).
            updates = {
                cv_step_initial: gr.update(visible=False),
                cv_step_jd: gr.update(visible=False),
                cv_step_clarify: gr.update(visible=False),
                cv_step_result: gr.update(visible=False),
            }
            if extra:
                updates.update(extra)
            return updates

        def _download_button_updates(
            state: dict,
            primary: gr.DownloadButton,
            alternates: list[gr.DownloadButton],
        ) -> dict:
            """Point the primary button at the recommended CV and fill one alternate
            slot per remaining CV, hiding any slot the current recommendation doesn't
            need. Shared by the panel and the contextual strip so both always offer the
            same set — the plan forbids a recommendation that hides an alternative."""
            recommended = state["recommended"]
            updates: dict = {
                primary: gr.update(
                    label=f"Download {CV_PROFILES[recommended].display_name}",
                    value=DOWNLOAD_PATHS[recommended],
                )
            }
            alternatives = state["alternatives"]
            for slot, button in enumerate(alternates):
                if slot < len(alternatives):
                    cv_id = alternatives[slot]
                    updates[button] = gr.update(
                        label=f"View {CV_PROFILES[cv_id].display_name}",
                        value=DOWNLOAD_PATHS[cv_id],
                        visible=True,
                    )
                else:
                    updates[button] = gr.update(visible=False)
            return updates

        def _result_updates(state: dict) -> dict:
            updates = _reset_cv_steps({cv_step_result: gr.update(visible=True)})
            updates[cv_result_heading] = gr.update(value=state["heading"])
            updates[cv_result_reason] = gr.update(value=state["reason"])
            updates.update(
                _download_button_updates(state, cv_download_recommended, cv_download_alternatives)
            )
            return updates

        def _state_to_updates(state: dict) -> dict:
            if state["step"] == "result":
                return _result_updates(state)
            if state["step"] == "clarify":
                return _reset_cv_steps({cv_step_clarify: gr.update(visible=True)})
            if state["step"] == "jd":
                return _reset_cv_steps({cv_step_jd: gr.update(visible=True)})
            return _reset_cv_steps({cv_step_initial: gr.update(visible=True)})

        def open_cv_panel(session_id: str, source: str) -> tuple:
            analytics.track_event("download_cv_opened", session_id=session_id, source=source)
            updates = _state_to_updates({"step": "initial"})
            updates[cv_panel_group] = gr.update(visible=True)
            updates[contact_panel_group] = gr.update(visible=False)
            return _to_outputs(CV_PANEL_STATE_OUTPUTS, updates)

        def close_cv_panel() -> tuple:
            return _to_outputs(CV_PANEL_STATE_OUTPUTS, {cv_panel_group: gr.update(visible=False)})

        def open_contact_panel(session_id: str, source: str) -> tuple:
            analytics.track_event("contact_seyi_clicked", session_id=session_id, source=source)
            return _to_outputs(
                CV_PANEL_STATE_OUTPUTS,
                {
                    contact_panel_group: gr.update(visible=True),
                    cv_panel_group: gr.update(visible=False),
                },
            )

        def close_contact_panel() -> tuple:
            return _to_outputs(
                CV_PANEL_STATE_OUTPUTS, {contact_panel_group: gr.update(visible=False)}
            )

        # cv_download_context/reco_download_context are `gr.State`s — their outputs
        # always take a plain new value directly, never `gr.update()` (that wrapping
        # convention is for visible components, and `_to_outputs`'s default no-op
        # value wouldn't make sense for a State slot anyway).
        CV_PANEL_OUTPUTS_WITH_CONTEXT = [*CV_PANEL_STATE_OUTPUTS, cv_download_context]

        def pick_ai_llm(session_id: str) -> tuple:
            analytics.track_event("cv_category_selected", session_id=session_id, category="AI_LLM")
            state = explicit_selection(CVId.AI_LLM_CV)
            _emit_cv_recommended(state, session_id, source="explicit")
            updates = _to_outputs(CV_PANEL_STATE_OUTPUTS, _state_to_updates(state))
            return (*updates, _download_context(state, "explicit"))

        def pick_principal_qe(session_id: str) -> tuple:
            analytics.track_event(
                "cv_category_selected", session_id=session_id, category="PRINCIPAL_QE"
            )
            state = explicit_selection(CVId.PRINCIPAL_QE_CV)
            _emit_cv_recommended(state, session_id, source="explicit")
            updates = _to_outputs(CV_PANEL_STATE_OUTPUTS, _state_to_updates(state))
            return (*updates, _download_context(state, "explicit"))

        def pick_data_quality(session_id: str) -> tuple:
            analytics.track_event(
                "cv_category_selected", session_id=session_id, category="DATA_QUALITY"
            )
            state = explicit_selection(CVId.DATA_QUALITY_CV)
            _emit_cv_recommended(state, session_id, source="explicit")
            updates = _to_outputs(CV_PANEL_STATE_OUTPUTS, _state_to_updates(state))
            return (*updates, _download_context(state, "explicit"))

        def pick_not_sure(session_id: str, chat_history: list[dict]) -> tuple:
            analytics.track_event(
                "cv_category_selected", session_id=session_id, category="NOT_SURE"
            )
            state = not_sure_selection(chat_history)
            _emit_cv_recommended(state, session_id, source="conversation")
            updates = _to_outputs(CV_PANEL_STATE_OUTPUTS, _state_to_updates(state))
            return (*updates, _download_context(state, "conversation"))

        def pick_paste_jd(session_id: str) -> tuple:
            analytics.track_event("cv_category_selected", session_id=session_id, category="JD")
            updates = _to_outputs(CV_PANEL_STATE_OUTPUTS, _state_to_updates({"step": "jd"}))
            return (*updates, {})

        def submit_clarify(session_id: str, clarify_text: str) -> tuple:
            state = clarify_selection(clarify_text)
            _emit_cv_recommended(state, session_id, source="conversation")
            updates = _to_outputs(CV_PANEL_STATE_OUTPUTS, _state_to_updates(state))
            return (*updates, _download_context(state, "conversation"))

        def submit_jd(session_id: str, jd_text: str) -> tuple:
            analytics.track_event("job_description_submitted", session_id=session_id)
            state = job_description_selection(jd_text)
            _emit_cv_recommended(state, session_id, source="job_description")
            updates = _to_outputs(CV_PANEL_STATE_OUTPUTS, _state_to_updates(state))
            return (*updates, _download_context(state, "job_description"))

        def start_over() -> tuple:
            return _to_outputs(CV_PANEL_STATE_OUTPUTS, _state_to_updates({"step": "initial"}))

        def log_recommended_download(session_id: str, context: dict) -> None:
            if context:
                analytics.track_event(
                    "recommended_cv_downloaded",
                    session_id=session_id,
                    cv_id=context.get("recommended"),
                    source=context.get("source"),
                )

        def log_alternative_download(slot: int):
            """One logger per alternate slot: the click carries no argument saying which
            button fired, so the slot index is bound at wiring time."""

            def _log(session_id: str, context: dict) -> None:
                alternatives = context.get("alternatives") or []
                if slot < len(alternatives):
                    analytics.track_event(
                        "alternative_cv_downloaded",
                        session_id=session_id,
                        cv_id=alternatives[slot],
                        source=context.get("source"),
                    )

            return _log

        def log_linkedin_click(session_id: str) -> None:
            analytics.track_event("linkedin_clicked", session_id=session_id)

        def log_github_click(session_id: str) -> None:
            analytics.track_event("github_clicked", session_id=session_id)

        header_download_btn.click(
            lambda sid: open_cv_panel(sid, "header"),
            inputs=[session_id_state],
            outputs=CV_PANEL_STATE_OUTPUTS,
            js=SHOW_CV_PANEL_JS,
        )
        cv_close_btn.click(close_cv_panel, outputs=CV_PANEL_STATE_OUTPUTS, js=HIDE_CV_PANEL_JS)
        header_contact_btn.click(
            lambda sid: open_contact_panel(sid, "header"),
            inputs=[session_id_state],
            outputs=CV_PANEL_STATE_OUTPUTS,
            js=SHOW_CONTACT_PANEL_JS,
        )
        reco_contact_btn.click(
            lambda sid: open_contact_panel(sid, "chat_recommendation"),
            inputs=[session_id_state],
            outputs=CV_PANEL_STATE_OUTPUTS,
            js=SHOW_CONTACT_PANEL_JS,
        )
        contact_close_btn.click(
            close_contact_panel, outputs=CV_PANEL_STATE_OUTPUTS, js=HIDE_CONTACT_PANEL_JS
        )

        cv_pick_ai_llm.click(
            pick_ai_llm, inputs=[session_id_state], outputs=CV_PANEL_OUTPUTS_WITH_CONTEXT
        )
        cv_pick_principal_qe.click(
            pick_principal_qe, inputs=[session_id_state], outputs=CV_PANEL_OUTPUTS_WITH_CONTEXT
        )
        cv_pick_data_quality.click(
            pick_data_quality, inputs=[session_id_state], outputs=CV_PANEL_OUTPUTS_WITH_CONTEXT
        )
        cv_pick_not_sure.click(
            pick_not_sure,
            inputs=[session_id_state, twin_chatbot],
            outputs=CV_PANEL_OUTPUTS_WITH_CONTEXT,
        )
        cv_pick_paste_jd.click(
            pick_paste_jd, inputs=[session_id_state], outputs=CV_PANEL_OUTPUTS_WITH_CONTEXT
        )
        cv_jd_submit.click(
            submit_jd,
            inputs=[session_id_state, cv_jd_input],
            outputs=CV_PANEL_OUTPUTS_WITH_CONTEXT,
        )
        cv_clarify_submit.click(
            submit_clarify,
            inputs=[session_id_state, cv_clarify_input],
            outputs=CV_PANEL_OUTPUTS_WITH_CONTEXT,
        )
        cv_jd_back.click(start_over, outputs=CV_PANEL_STATE_OUTPUTS)
        cv_clarify_back.click(start_over, outputs=CV_PANEL_STATE_OUTPUTS)
        cv_result_back.click(start_over, outputs=CV_PANEL_STATE_OUTPUTS)

        cv_download_recommended.click(
            log_recommended_download, inputs=[session_id_state, cv_download_context], outputs=[]
        )
        for slot, button in enumerate(cv_download_alternatives):
            button.click(
                log_alternative_download(slot),
                inputs=[session_id_state, cv_download_context],
                outputs=[],
            )
        linkedin_track_btn.click(log_linkedin_click, inputs=[session_id_state], outputs=[])
        github_track_btn.click(log_github_click, inputs=[session_id_state], outputs=[])

        RECO_OUTPUTS = [
            reco_panel_group,
            reco_heading,
            reco_reason,
            reco_download_primary,
            *reco_download_alts,
        ]
        RECO_OUTPUTS_WITH_CONTEXT = [*RECO_OUTPUTS, reco_download_context, reco_last_analysed_state]

        def on_chat_history_change(
            chat_history: list[dict], session_id: str, last_analysed: str
        ) -> tuple:
            message = _last_user_message(chat_history)
            reco = contextual_recommendation(chat_history)
            if reco is None:
                # Nothing to show: either no user message yet, or no routing signal in the
                # latest one. `message or last_analysed` preserves the distinction — an
                # empty history must not clear what was last analysed.
                updates = _to_outputs(RECO_OUTPUTS, {reco_panel_group: gr.update(visible=False)})
                return (*updates, {}, message or last_analysed)

            # Only fire once per genuinely new user message, not once per streamed
            # token — the chatbot's value (and this `.change()` event) mutates on
            # every chunk of the assistant's reply while the user's own last message
            # stays the same for the whole turn.
            if message != last_analysed:
                _emit_cv_recommended(reco, session_id, "conversation")
            updates = _to_outputs(
                RECO_OUTPUTS,
                {
                    reco_panel_group: gr.update(visible=True),
                    reco_heading: gr.update(value=reco["heading"]),
                    reco_reason: gr.update(value=reco["reason"]),
                    **_download_button_updates(reco, reco_download_primary, reco_download_alts),
                },
            )
            return (*updates, _download_context(reco, "conversation"), message)

        twin_chatbot.change(
            on_chat_history_change,
            inputs=[twin_chatbot, session_id_state, reco_last_analysed_state],
            outputs=RECO_OUTPUTS_WITH_CONTEXT,
        )
        reco_download_primary.click(
            log_recommended_download,
            inputs=[session_id_state, reco_download_context],
            outputs=[],
        )
        for slot, button in enumerate(reco_download_alts):
            button.click(
                log_alternative_download(slot),
                inputs=[session_id_state, reco_download_context],
                outputs=[],
            )

        CONTACT_FORM_OUTPUTS = [
            contact_status,
            contact_name,
            contact_email,
            contact_role,
            contact_company,
            contact_jd,
            contact_message,
        ]

        def on_contact_submit(
            name: str,
            email: str,
            role_title: str,
            company: str,
            job_description: str,
            message: str,
        ) -> tuple[dict, ...]:
            result = submit_contact_enquiry(
                email=email or "",
                name=name or "",
                role_title=role_title or "",
                company=company or "",
                job_description=job_description or "",
                message=message or "",
            )
            if result.get("recorded"):
                status = "Thanks — I've passed this straight to Seyi, and he'll follow up directly."
                return _to_outputs(
                    CONTACT_FORM_OUTPUTS,
                    {
                        contact_status: gr.update(value=status, visible=True),
                        contact_name: gr.update(value=""),
                        contact_email: gr.update(value=""),
                        contact_role: gr.update(value=""),
                        contact_company: gr.update(value=""),
                        contact_jd: gr.update(value=""),
                        contact_message: gr.update(value=""),
                    },
                )
            reason = result.get("reason", "something went wrong")
            status = (
                f"Sorry, that didn't go through ({reason}). "
                "Please check the email address and try again."
            )
            return _to_outputs(
                CONTACT_FORM_OUTPUTS, {contact_status: gr.update(value=status, visible=True)}
            )

        contact_submit_btn.click(
            on_contact_submit,
            inputs=[
                contact_name,
                contact_email,
                contact_role,
                contact_company,
                contact_jd,
                contact_message,
            ],
            outputs=CONTACT_FORM_OUTPUTS,
        )

    # Gradio's default is one concurrent request process-wide with an unbounded queue,
    # so a handful of slow clients can starve real recruiters indefinitely. Allow a few
    # in flight and reject rather than endlessly enqueue once the backlog is full.
    demo.queue(max_size=32, default_concurrency_limit=4)

    # Bind explicitly rather than relying on GRADIO_SERVER_NAME/GRADIO_SERVER_PORT being
    # set in the host dashboard: Render (and most PaaS) inject `PORT`, which Gradio does
    # not read, and default to 127.0.0.1 — unreachable from outside the container.
    demo.launch(
        css=CSS,
        js=JS,
        theme=gr.themes.Base(),
        server_name=os.getenv("GRADIO_SERVER_NAME", "0.0.0.0"),  # noqa: S104
        server_port=int(os.getenv("PORT", os.getenv("GRADIO_SERVER_PORT", "7860"))),
    )
