"""Guards on the visitor-facing copy that Phase 9 specified exactly."""

import styles

REMOVED_EXAMPLES = (
    "How can I arrange a conversation with Seyi?",
    "How does Seyi evaluate RAG systems and AI agents?",
    "Summarise Seyi's suitability for a Lead QA role.",
)


def test_agentic_ai_example_prompt_is_offered():
    assert "What experience does Seyi have with agentic workflows and generative AI?" in (
        styles.EXAMPLES
    )


def test_removed_example_prompts_are_gone():
    for prompt in REMOVED_EXAMPLES:
        assert prompt not in styles.EXAMPLES
