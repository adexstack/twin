import json
import logging
import os
import re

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


def record_user_details(email: str, name: str = "Name not provided", notes: str = "not provided") -> dict:
    if not EMAIL_PATTERN.match(email):
        logger.warning("Rejected tool-supplied email with invalid format")
        return {"recorded": False, "reason": "invalid email format"}
    try:
        push(f"Recording interest from {name} with email {email} and notes {notes}")
    except requests.RequestException as exc:
        logger.error("Pushover notification failed for %s: %s", mask_email(email), exc)
        return {"recorded": False, "reason": "notification service unavailable"}
    return {"recorded": True}


def record_unknown_question(question: str) -> dict:
    try:
        push(f"Recording {question} asked that I couldn't answer")
    except requests.RequestException as exc:
        logger.error("Pushover notification failed while recording unknown question: %s", exc)
        return {"recorded": False, "reason": "notification service unavailable"}
    return {"recorded": True}


record_user_details_json = {
    "name": "record_user_details",
    "description": "Use this tool to record that a user is interested in being in touch and provided an email address",
    "parameters": {
        "type": "object",
        "properties": {
            "email": {"type": "string", "description": "The email address of this user"},
            "name": {"type": "string", "description": "The user's name, if they provided it"},
            "notes": {
                "type": "string",
                "description": "Any additional info about the conversation that's worth recording to give context",
            },
        },
        "required": ["email"],
        "additionalProperties": False,
    },
}

record_unknown_question_json = {
    "name": "record_unknown_question",
    "description": "Always use this tool to record any question that couldn't be answered as you didn't know the answer",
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
        result = tool(**arguments) if tool else {"error": f"Unknown tool: {tool_name}"}
        results.append(
            {"role": "tool", "content": json.dumps(result), "tool_call_id": tool_call["id"]}
        )
    return results
