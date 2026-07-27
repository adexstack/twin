import importlib
import os

import context


def test_profile_loads_from_a_different_working_directory(monkeypatch, tmp_path):
    original_cwd = os.getcwd()
    monkeypatch.chdir(tmp_path)
    try:
        reloaded = importlib.reload(context)
        assert reloaded.summary.strip() != ""
        assert reloaded.linkedin.strip() != ""
        assert reloaded.summary in reloaded.TWIN_SYSTEM_PROMPT
    finally:
        monkeypatch.chdir(original_cwd)
        importlib.reload(context)
