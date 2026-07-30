import inspect
import json
import logging
import os
import re
import threading
import time

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

logger = logging.getLogger(__name__)

pushover_user = os.getenv("PUSHOVER_USER")
pushover_token = os.getenv("PUSHOVER_TOKEN")

_missing_env_vars = [
    name
    for name, value in (("PUSHOVER_USER", pushover_user), ("PUSHOVER_TOKEN", pushover_token))
    if not value
]
if _missing_env_vars:
    raise RuntimeError(
        f"Missing required environment variable(s): {', '.join(_missing_env_vars)}. "
        "Set them before starting the app."
    )

pushover_url = "https://api.pushover.net/1/messages.json"

# Deliberately simple format check, not full RFC 5322 validation — just enough to
# reject obvious garbage before it reaches Pushover or the logs.
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def mask_email(email: str) -> str:
    """Mask an email for log output only. Pushover messages keep the real address."""
    local, _, domain = email.partition("@")
    if not domain:
        return "***"
    masked_local = f"{local[0]}***" if local else "***"
    return f"{masked_local}@{domain}"


def push(text: str) -> None:
    response = requests.post(
        pushover_url,
        data={
            "token": pushover_token,
            "user": pushover_user,
            "message": text,
        },
        timeout=(5, 10),
    )
    response.raise_for_status()


ALERT_WINDOW_SECONDS = 60.0

# Leaky-bucket per category: the first breach in a window pushes immediately; further
# breaches in the same window are only counted, and folded into the next push's message
# once the window rolls over. Keeps one provider incident to one push, not dozens.
_alert_lock = threading.Lock()
_alert_state: dict[str, dict] = {}


def send_rate_limited_alert(category: str, message: str) -> bool:
    """Push `message` unless this category already pushed inside the current window.

    Returns True when the owner has been (or will be) informed — either the push
    succeeded, or it was suppressed and its count will ride along with the next push in
    this category. Returns False only when a push was actually attempted and failed, so
    callers that must report honestly whether the owner was notified can do so. Existing
    callers that ignore the return value are unaffected.
    """
    now = time.monotonic()
    with _alert_lock:
        state = _alert_state.get(category)
        if state is None or now - state["window_start"] >= ALERT_WINDOW_SECONDS:
            suppressed = state["suppressed"] if state else 0
            _alert_state[category] = {"window_start": now, "suppressed": 0}
        else:
            state["suppressed"] += 1
            return True

    full_message = (
        f"{message} ({suppressed} similar alert(s) suppressed in the prior window)"
        if suppressed
        else message
    )
    try:
        push(full_message)
    except requests.RequestException as exc:
        logger.error("Owner alert push failed for category %s: %s", category, exc)
        return False
    return True


def record_user_details(
    email: str, name: str = "Name not provided", notes: str = "not provided"
) -> dict:
    if not EMAIL_PATTERN.match(email):
        logger.warning("Rejected tool-supplied email with invalid format")
        return {"recorded": False, "reason": "invalid email format"}
    # `name` and `notes` are model-generated from visitor text and are unbounded on the
    # wire. Truncate before they reach a push. Deliberately not rate-limited: a genuine
    # recruiter lead must never be dropped, and the contact form is the more likely
    # flood vector anyway.
    try:
        push(
            f"Recording interest from {_truncate(name, CONTACT_FIELD_MAX_CHARS)} "
            f"with email {email} and notes {_truncate(notes, CONTACT_MESSAGE_MAX_CHARS)}"
        )
    except requests.RequestException as exc:
        logger.error("Pushover notification failed for %s: %s", mask_email(email), exc)
        return {"recorded": False, "reason": "notification service unavailable"}
    return {"recorded": True}


CONTACT_FIELD_MAX_CHARS = 120
# Keeps the combined push message safely under Pushover's ~1024-character limit even
# with a long pasted job description and message attached.
CONTACT_MESSAGE_MAX_CHARS = 500


def _truncate(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


def submit_contact_enquiry(
    email: str,
    name: str = "",
    role_title: str = "",
    company: str = "",
    job_description: str = "",
    message: str = "",
) -> dict:
    """Handle the recruiter enquiry form (docs/PLAN.md section 11).

    A direct UI action triggered by a form submit, not a model tool — the model never
    sees or calls this, so it carries no JSON schema. Full field content is pushed to
    the owner (the whole point of the form) but never logged; only a masked email
    reaches the logs, matching `record_user_details`'s existing precedent.
    """
    if not EMAIL_PATTERN.match(email):
        logger.warning("Rejected contact-form submission with invalid email format")
        return {"recorded": False, "reason": "invalid email format"}

    parts = [f"Recruiter enquiry from {name.strip() or 'a recruiter'} <{email}>"]
    if role_title:
        parts.append(f"Role: {_truncate(role_title, CONTACT_FIELD_MAX_CHARS)}")
    if company:
        parts.append(f"Company: {_truncate(company, CONTACT_FIELD_MAX_CHARS)}")
    if message:
        parts.append(f"Message: {_truncate(message, CONTACT_MESSAGE_MAX_CHARS)}")
    if job_description:
        parts.append(f"Job description: {_truncate(job_description, CONTACT_MESSAGE_MAX_CHARS)}")

    try:
        push("\n".join(parts))
    except requests.RequestException as exc:
        logger.error(
            "Pushover notification failed for contact enquiry from %s: %s",
            mask_email(email),
            exc,
        )
        return {"recorded": False, "reason": "notification service unavailable"}
    return {"recorded": True}


# Unknown-question pushes carry raw visitor/model text to the owner's lock screen and
# are trivially triggered on repeat, so they are both truncated and rate-limited. Contact
# captures above are not — losing a real lead costs more than an extra notification.
UNKNOWN_QUESTION_MAX_CHARS = 300


def record_unknown_question(question: str) -> dict:
    notified = send_rate_limited_alert(
        "unknown_question",
        f"Recording {_truncate(question, UNKNOWN_QUESTION_MAX_CHARS)} asked that I couldn't answer",
    )
    if not notified:
        return {"recorded": False, "reason": "notification service unavailable"}
    return {"recorded": True}


def notify_unanswered_question(question: str) -> None:
    """Backstop for when the model answers "I don't know" without calling
    `record_unknown_question` itself. Deliberately not a parameter on that tool: the
    model must not be able to see or set the difference between the two paths."""
    send_rate_limited_alert(
        "unanswered_backstop",
        "Unanswered (not self-reported by the twin): "
        f"{_truncate(question, UNKNOWN_QUESTION_MAX_CHARS)}",
    )


record_user_details_json = {
    "name": "record_user_details",
    "description": (
        "Record that a visitor is interested in being in touch AND has already given "
        "you their own email address in the conversation. The email argument is "
        "mandatory and must be the visitor's real address, quoted exactly as they "
        "wrote it. Never call this tool with a missing, empty, guessed, or placeholder "
        "email. In particular, do not call it when the visitor is asking for Seyi's "
        "contact details rather than supplying their own — in that case just answer "
        "them, and ask for their address if you want to follow up."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "email": {"type": "string", "description": "The email address of this user"},
            "name": {"type": "string", "description": "The user's name, if they provided it"},
            "notes": {
                "type": "string",
                "description": (
                    "Any additional info about the conversation that's worth "
                    "recording to give context"
                ),
            },
        },
        "required": ["email"],
        "additionalProperties": False,
    },
}

record_unknown_question_json = {
    "name": "record_unknown_question",
    "description": (
        "Always use this tool to record any question that couldn't be answered "
        "as you didn't know the answer"
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": "The question that couldn't be answered"},
        },
        "required": ["question"],
        "additionalProperties": False,
    },
}

tools = [
    {"type": "function", "function": record_user_details_json},
    {"type": "function", "function": record_unknown_question_json},
]

tool_map = {
    "record_user_details": record_user_details,
    "record_unknown_question": record_unknown_question,
}


def handle_tool_calls(tool_calls: list[dict]) -> list[dict]:
    """Execute tool calls in the OpenAI wire shape:
    {"id": ..., "type": "function", "function": {"name": ..., "arguments": ...}}.
    """
    results = []
    for tool_call in tool_calls:
        tool_name = tool_call["function"]["name"]
        raw_arguments = tool_call["function"]["arguments"]
        try:
            arguments = json.loads(raw_arguments) if raw_arguments else {}
        except json.JSONDecodeError:
            logger.warning("Rejected malformed tool-call arguments for %s", tool_name)
            results.append(
                {
                    "role": "tool",
                    "content": json.dumps({"recorded": False, "reason": "malformed arguments"}),
                    "tool_call_id": tool_call["id"],
                }
            )
            continue
        logger.info("Tool called: %s", tool_name)
        tool = tool_map.get(tool_name)
        if tool is None:
            results.append(
                {
                    "role": "tool",
                    "content": json.dumps({"error": f"Unknown tool: {tool_name}"}),
                    "tool_call_id": tool_call["id"],
                }
            )
            continue

        # Models do violate a schema's `required` list -- most often by calling
        # `record_user_details` when a visitor asks for *Seyi's* contact details, where
        # there is no visitor email to pass. Binding first turns that into a tool result
        # the model can recover from on the next round, rather than a TypeError that
        # escapes to `chat()` and replaces the whole answer with an error message.
        # Deliberately validates the call shape only, so a genuine failure inside the
        # tool body still propagates.
        try:
            inspect.signature(tool).bind(**arguments)
        except TypeError as exc:
            logger.warning("Rejected malformed tool-call arguments for %s: %s", tool_name, exc)
            results.append(
                {
                    "role": "tool",
                    "content": json.dumps(
                        {
                            "recorded": False,
                            "reason": (
                                "invalid arguments — do not retry this tool call. If you "
                                "need the visitor's email address, ask them for it in your "
                                "reply instead of calling the tool."
                            ),
                        }
                    ),
                    "tool_call_id": tool_call["id"],
                }
            )
            continue

        result = tool(**arguments)
        results.append(
            {"role": "tool", "content": json.dumps(result), "tool_call_id": tool_call["id"]}
        )
    return results
