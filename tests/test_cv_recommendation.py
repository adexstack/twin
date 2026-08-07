import json
import logging

import app
from cv_routing import CV_PROFILES, Classification, CVId, classify_intent, other_cv_ids


def _get_logged_event(caplog):
    for record in caplog.records:
        if record.message.startswith("analytics_event "):
            return json.loads(record.message[len("analytics_event ") :])
    return None


class TestExplicitSelection:
    def test_ai_llm_pick_recommends_ai_llm_cv(self):
        result = app.explicit_selection(CVId.AI_LLM_CV)
        assert result["step"] == "result"
        assert result["recommended"] == CVId.AI_LLM_CV
        assert result["alternatives"] == other_cv_ids(CVId.AI_LLM_CV)
        assert "AI Quality & LLM Evaluation CV" in result["heading"]

    def test_principal_qe_pick_recommends_principal_qe_cv(self):
        result = app.explicit_selection(CVId.PRINCIPAL_QE_CV)
        assert result["recommended"] == CVId.PRINCIPAL_QE_CV
        assert result["alternatives"] == other_cv_ids(CVId.PRINCIPAL_QE_CV)

    def test_data_quality_pick_recommends_data_quality_cv(self):
        result = app.explicit_selection(CVId.DATA_QUALITY_CV)
        assert result["recommended"] == CVId.DATA_QUALITY_CV
        assert result["alternatives"] == other_cv_ids(CVId.DATA_QUALITY_CV)
        assert "Data Quality & Databricks Test Lead CV" in result["heading"]

    def test_every_explicit_pick_keeps_all_other_cvs_reachable(self):
        for cv_id in CVId:
            result = app.explicit_selection(cv_id)
            assert len(result["alternatives"]) == len(CV_PROFILES) - 1
            assert cv_id not in result["alternatives"]

    def test_explicit_pick_never_touches_the_classifier(self, monkeypatch):
        # Explicit selection must outrank inference (docs/PLAN.md section 4) -- it
        # must not even call classify_intent.
        def fail(*_a, **_k):
            raise AssertionError("explicit_selection must not classify anything")

        monkeypatch.setattr("app.classify_intent", fail)
        app.explicit_selection(CVId.AI_LLM_CV)


class TestInferredRecommendation:
    def test_unknown_falls_back_to_default_with_every_other_id_present(self):
        result = app.inferred_recommendation(classify_intent("unrelated small talk"))
        assert result["recommended"] == app.DEFAULT_CV_ID
        assert result["alternatives"] == other_cv_ids(app.DEFAULT_CV_ID)
        assert app.LOW_CONFIDENCE_REASON in result["reason"]

    def test_default_cv_is_principal_qe(self):
        """Bug 5 (owner-reported): the low-signal default recommended the AI/LLM CV;
        the owner's rule is "when unsure, always make Principal Quality Engineering CV
        the default"."""
        assert app.DEFAULT_CV_ID == CVId.PRINCIPAL_QE_CV

    def test_ai_llm_classification_surfaces_matched_terms_as_strengths(self):
        result = app.inferred_recommendation(
            classify_intent("RAG evaluation and hallucination testing")
        )
        assert result["recommended"] == CVId.AI_LLM_CV
        assert "Relevant strengths" in result["reason"]
        assert "rag" in result["reason"]

    def test_every_alternative_is_named_in_the_reason(self):
        result = app.inferred_recommendation(classify_intent("Playwright and CI/CD"))
        assert "remain available" in result["reason"]
        for cv_id in result["alternatives"]:
            assert CV_PROFILES[cv_id].display_name in result["reason"]

    def test_data_quality_classification_surfaces_matched_terms_as_strengths(self):
        result = app.inferred_recommendation(
            classify_intent("Databricks Delta Lake ETL validation")
        )
        assert result["recommended"] == CVId.DATA_QUALITY_CV
        assert "Relevant strengths" in result["reason"]
        assert "databricks" in result["reason"]


class TestConversationHelpers:
    def test_conversation_user_text_joins_only_user_turns(self):
        history = [
            {"role": "user", "content": "What about RAG evaluation?"},
            {"role": "assistant", "content": "I have direct experience there."},
            {"role": "user", "content": "And hallucination testing?"},
        ]
        text = app._conversation_user_text(history)
        assert "RAG evaluation" in text
        assert "hallucination testing" in text
        assert "direct experience" not in text

    def test_conversation_user_text_handles_empty_history(self):
        assert app._conversation_user_text([]) == ""
        assert app._conversation_user_text(None) == ""

    def test_last_user_message_returns_most_recent(self):
        history = [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "reply"},
            {"role": "user", "content": "second"},
        ]
        assert app._last_user_message(history) == "second"

    def test_last_user_message_empty_history(self):
        assert app._last_user_message([]) == ""


class TestNotSureSelection:
    def test_no_conversation_asks_clarifying_question(self):
        result = app.not_sure_selection([])
        assert result == {"step": "clarify"}

    def test_conversation_with_signal_skips_clarify_step(self):
        history = [{"role": "user", "content": "What's Seyi's Playwright and CI/CD experience?"}]
        result = app.not_sure_selection(history)
        assert result["step"] == "result"
        assert result["recommended"] == CVId.PRINCIPAL_QE_CV


class TestClarifyAndJobDescriptionSelection:
    def test_clarify_selection_always_returns_a_result(self):
        result = app.clarify_selection("")
        assert result["step"] == "result"
        assert result["recommended"] == app.DEFAULT_CV_ID  # low-signal fallback

    def test_clarify_selection_uses_classifier(self):
        result = app.clarify_selection("SDET automation framework leadership")
        assert result["recommended"] == CVId.PRINCIPAL_QE_CV

    def test_job_description_selection_matches_plan_example(self):
        jd = (
            "This role emphasises RAG evaluation, Python test automation, agentic "
            "workflows and LLM observability."
        )
        result = app.job_description_selection(jd)
        assert result["step"] == "result"
        assert result["recommended"] == CVId.AI_LLM_CV
        assert result["alternatives"] == other_cv_ids(CVId.AI_LLM_CV)

    def test_job_description_for_a_data_platform_role_recommends_data_quality_cv(self):
        jd = (
            "Data Quality Test Lead: validate Databricks ETL pipelines, Delta Lake "
            "medallion layers, SQL transformation rules and reconciliation controls."
        )
        result = app.job_description_selection(jd)
        assert result["recommended"] == CVId.DATA_QUALITY_CV


class TestContextualRecommendation:
    def test_no_history_returns_none(self):
        assert app.contextual_recommendation([]) is None

    def test_unknown_intent_returns_none(self):
        history = [{"role": "user", "content": "Tell me about Seyi."}]
        assert app.contextual_recommendation(history) is None

    def test_ai_llm_intent_recommends_ai_llm_cv(self):
        history = [
            {"role": "user", "content": "What experience does Seyi have testing RAG systems?"}
        ]
        result = app.contextual_recommendation(history)
        assert result is not None
        assert result["recommended"] == CVId.AI_LLM_CV
        assert result["alternatives"] == other_cv_ids(CVId.AI_LLM_CV)

    def test_only_considers_the_latest_user_message(self):
        history = [
            {"role": "user", "content": "What's Seyi's Playwright experience?"},
            {"role": "assistant", "content": "..."},
            {"role": "user", "content": "Tell me about Seyi."},
        ]
        # Latest message has no signal -> None, even though an earlier one did.
        assert app.contextual_recommendation(history) is None


class TestDownloadPaths:
    def test_every_cv_id_has_a_download_path(self):
        assert set(app.DOWNLOAD_PATHS) == set(CVId)
        assert len(app.DOWNLOAD_PATHS) == len(CV_PROFILES)

    def test_download_paths_use_friendly_names(self):
        from cv_routing import CV_PROFILES

        for cv_id, path in app.DOWNLOAD_PATHS.items():
            assert path.endswith(CV_PROFILES[cv_id].download_name)


def test_classification_enum_has_only_the_controlled_values():
    """CLAUDE.md pins the controlled value space -- widening it is a governance change
    to docs/PLAN.md section 7, never an incidental code edit."""
    assert {c.value for c in Classification} == {
        "AI_LLM",
        "PRINCIPAL_QE",
        "DATA_QUALITY",
        "HYBRID",
        "UNKNOWN",
    }


class TestDownloadContext:
    def test_result_step_returns_coarse_context(self):
        state = app.explicit_selection(CVId.AI_LLM_CV)
        context = app._download_context(state, "explicit")
        assert context == {
            "recommended": "AI_LLM_CV",
            "alternatives": ["PRINCIPAL_QE_CV", "DATA_QUALITY_CV"],
            "source": "explicit",
        }

    def test_non_result_step_returns_empty_context(self):
        assert app._download_context({"step": "clarify"}, "conversation") == {}


class TestEmitCVRecommended:
    def test_fires_analytics_event_for_a_result_state(self, caplog):
        state = app.explicit_selection(CVId.AI_LLM_CV)
        with caplog.at_level(logging.INFO, logger="analytics"):
            app._emit_cv_recommended(state, "session123", source="explicit")

        event = _get_logged_event(caplog)
        assert event == {
            "event": "cv_recommended",
            "session_id": "session123",
            "source": "explicit",
            "classification": "AI_LLM_CV",
            "confidence_band": "high",
            "recommended_cv": "AI_LLM_CV",
            "alternative_cvs": "PRINCIPAL_QE_CV,DATA_QUALITY_CV",
        }

    def test_no_event_for_a_non_result_state(self, caplog):
        with caplog.at_level(logging.INFO, logger="analytics"):
            app._emit_cv_recommended({"step": "clarify"}, "session123", source="conversation")

        assert _get_logged_event(caplog) is None

    def test_never_leaks_raw_confidence_score_or_visitor_text(self, caplog):
        state = app.job_description_selection("RAG evaluation and hallucination testing")
        with caplog.at_level(logging.INFO, logger="analytics"):
            app._emit_cv_recommended(state, "session123", source="conversation")

        event = _get_logged_event(caplog)
        assert event["confidence_band"] in {"high", "medium", "low"}
        assert "RAG evaluation" not in json.dumps(event)
