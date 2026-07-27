"""Import-time env-var validation.

`tools.py` and the OpenAI SDK client in `app.py` both validate required env vars at
import time, and conftest.py sets dummy values (and permanently neuters
`dotenv.load_dotenv`) before the first import so the rest of the suite can import
those modules freely. These tests specifically undo the env vars and reload the
module to prove the validation actually fires, then restore state.

`app` and `tools` are imported at module level, not inside the test functions --
this guarantees the *first* import of each happens during this file's own
collection, with valid dummy env vars still in place, before either test function's
body runs and deletes a var. Without this, running this file in isolation
(`pytest tests/test_env.py`) would make the OPENAI_API_KEY test's own `import app`
the first-ever import of `app` in the process, with the key already deleted --
raising immediately, outside the `pytest.raises` block, and failing the test. This
was found on adversarial review of Phase 7 and is fixed by this module-level import.
"""

import importlib

import openai as openai_sdk
import pytest

import app
import tools


def test_missing_pushover_vars_raises_at_import(monkeypatch):
    monkeypatch.delenv("PUSHOVER_USER", raising=False)
    monkeypatch.delenv("PUSHOVER_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="PUSHOVER_USER"):
        importlib.reload(tools)

    # Restore for any test that runs after this one in the same session.
    monkeypatch.undo()
    importlib.reload(tools)


def test_missing_openai_api_key_raises_at_import(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(openai_sdk.OpenAIError):
        importlib.reload(app)

    monkeypatch.undo()
    importlib.reload(app)
