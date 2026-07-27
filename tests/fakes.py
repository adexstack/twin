"""Test doubles standing in for the OpenAI streaming response shape.

`app.chat()` only ever accesses these objects by attribute (`chunk.choices[0].delta.content`,
`.tool_calls`, `.finish_reason`), so plain `SimpleNamespace` trees are enough -- no need to
construct real SDK response types.
"""

from types import SimpleNamespace


def make_tool_call_delta(
    index: int,
    id: str | None = None,
    name: str | None = None,
    arguments: str | None = None,
):
    return SimpleNamespace(
        index=index,
        id=id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def make_chunk(
    content: str | None = None,
    tool_calls: list | None = None,
    finish_reason: str | None = None,
):
    delta = SimpleNamespace(content=content, tool_calls=tool_calls)
    choice = SimpleNamespace(delta=delta, finish_reason=finish_reason)
    return SimpleNamespace(choices=[choice])


class FakeStream:
    """A context-manager-and-iterable double for the object `stream=True` returns."""

    def __init__(self, chunks: list):
        self._chunks = chunks
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def __iter__(self):
        return iter(self._chunks)

    def close(self):
        self.closed = True
