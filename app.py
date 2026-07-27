import logging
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
    messages = system + history + [{"role": "user", "content": message}]
    yield THINKING_STATUS
    accumulated_text = ""
    try:
        for _round_num in range(MAX_TOOL_ROUNDS):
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
                        round_text += delta.content
                        accumulated_text += delta.content
                        yield accumulated_text
                    if delta.tool_calls:
                        _accumulate_tool_call_deltas(tool_buffers, delta.tool_calls)
                    if choice.finish_reason:
                        finish_reason = choice.finish_reason

            if finish_reason != "tool_calls":
                return

            tool_calls = _finalize_tool_calls(tool_buffers)
            messages.append(
                {"role": "assistant", "content": round_text or None, "tool_calls": tool_calls}
            )
            messages.extend(handle_tool_calls(tool_calls))

        logger.warning("Tool-call round limit (%d) reached without a final answer", MAX_TOOL_ROUNDS)
        yield FRIENDLY_ERROR_MESSAGE
    except (APITimeoutError, APIConnectionError, RateLimitError, APIStatusError) as exc:
        logger.error("OpenAI request failed: %s", exc)
        yield FRIENDLY_ERROR_MESSAGE
    except Exception as exc:
        logger.error("Unexpected error in chat(): %s", exc, exc_info=True)
        yield FRIENDLY_ERROR_MESSAGE


if __name__ == "__main__":
    gr.ChatInterface(
        chat,
        examples=EXAMPLES,
        title="Digital Twin",
        description="Talk to my AI twin about my career",
        chatbot=gr.Chatbot(show_label=False),
    ).launch(css=CSS, js=JS, theme=gr.themes.Base())
