"""Shared test setup.

Both `dotenv.load_dotenv` neutering and the env-var defaults below happen at
collection time (module scope, not inside a fixture), before any test module does
`import app` / `import tools` -- both modules call `load_dotenv(override=True)` and
validate required env vars at import time.

`load_dotenv` is replaced with a no-op *before* setting the dummy env vars, and for
the whole test session, not just per-test via monkeypatch. Without this, `tools.py`
and `app.py`'s own `load_dotenv(override=True)` calls would read the developer's
real local `.env` and overwrite these dummy values with real credentials -- which
happened during Phase 7 review: a test that reached a real `push()` call very
nearly sent a real Pushover notification using a real token before this fix.
"""

import dotenv

dotenv.load_dotenv = lambda *args, **kwargs: None

import os

os.environ["PUSHOVER_USER"] = "test-pushover-user"
os.environ["PUSHOVER_TOKEN"] = "test-pushover-token"
os.environ["OPENAI_API_KEY"] = "test-openai-key"

import pytest


@pytest.fixture(autouse=True)
def block_real_network_calls(monkeypatch):
    """Safety net: a test that exercises Pushover must explicitly mock the call.
    Anything that reaches `requests.post` unmocked fails loudly instead of sending
    a real notification with whatever credentials happen to be in the environment."""

    def _fail(*args, **kwargs):
        raise AssertionError("Unmocked requests.post call attempted during tests")

    monkeypatch.setattr("requests.post", _fail)
