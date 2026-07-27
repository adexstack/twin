"""Static assertions on the system prompt's hard behavioral invariants.

Deliberately narrow: only checks rules that already exist in context.py today.
Phase 8 (prompt hardening) will add more -- e.g. third-person framing, treating
profile documents explicitly as untrusted data -- and should extend this file
rather than this test asserting requirements the prompt doesn't implement yet.
"""

import context


def test_prompt_instructs_recording_unknown_questions_instead_of_guessing():
    prompt = context.TWIN_SYSTEM_PROMPT.lower()
    assert "never make up an answer" in prompt
    assert "record the question" in prompt


def test_prompt_discloses_ai_nature():
    prompt = context.TWIN_SYSTEM_PROMPT.lower()
    assert "you are an ai" in prompt


def test_prompt_embeds_both_profile_sources():
    prompt = context.TWIN_SYSTEM_PROMPT
    assert context.summary in prompt
    assert context.linkedin in prompt
