import pytest

from cv_routing import (
    CV_PROFILES,
    CVS_DIR,
    Classification,
    CVId,
    InvalidCVIdError,
    alternative_cv_id,
    classify_intent,
    resolve_cv_path,
)


class TestCVProfiles:
    def test_both_approved_cvs_are_registered(self):
        assert set(CV_PROFILES) == {CVId.AI_LLM_CV, CVId.PRINCIPAL_QE_CV}

    def test_source_filenames_match_plan_section_3(self):
        assert CV_PROFILES[CVId.AI_LLM_CV].filename == "Seyi_Adedokun_AI_LLM_RAG_MCP_QA_Lead_CV.pdf"
        assert (
            CV_PROFILES[CVId.PRINCIPAL_QE_CV].filename
            == "Seyi_Adedokun_Senior_SDET_Principal_Test_Engineer_CV.pdf"
        )

    def test_download_names_follow_recommended_naming(self):
        assert (
            CV_PROFILES[CVId.AI_LLM_CV].download_name
            == "Seyi-Adedokun-AI-Quality-LLM-Evaluation-CV.pdf"
        )
        assert (
            CV_PROFILES[CVId.PRINCIPAL_QE_CV].download_name
            == "Seyi-Adedokun-Principal-Quality-Engineering-CV.pdf"
        )

    def test_alternative_is_always_the_other_cv(self):
        assert alternative_cv_id(CVId.AI_LLM_CV) is CVId.PRINCIPAL_QE_CV
        assert alternative_cv_id(CVId.PRINCIPAL_QE_CV) is CVId.AI_LLM_CV


class TestResolveCVPath:
    def test_resolves_both_approved_ids_to_existing_files(self):
        for cv_id in CVId:
            path = resolve_cv_path(cv_id.value)
            assert path.is_file()
            assert path.parent == CVS_DIR

    @pytest.mark.parametrize(
        "bad_id",
        [
            "",
            "UNKNOWN_CV",
            "../../etc/passwd",
            "AI_LLM_CV/../../etc/passwd",
            "AI_LLM_CV; rm -rf /",
            "/etc/passwd",
            "ai_llm_cv",  # case must match exactly, no fuzzy acceptance
            "PRINCIPAL_QE_CV.pdf",
            "<script>alert(1)</script>",
        ],
    )
    def test_rejects_unapproved_or_malicious_ids(self, bad_id):
        with pytest.raises(InvalidCVIdError):
            resolve_cv_path(bad_id)

    def test_rejects_traversal_even_if_it_would_resolve_inside_cvs_dir(self):
        # A same-directory reference must still be rejected: only the two exact
        # enum values are ever accepted, regardless of where they'd resolve to.
        traversal_id = f"../cvs/{CV_PROFILES[CVId.AI_LLM_CV].filename}"
        with pytest.raises(InvalidCVIdError):
            resolve_cv_path(traversal_id)


class TestClassifyIntentLabelledDataset:
    """Labelled dataset from docs/PLAN.md section 14."""

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("What RAG evaluation experience does Seyi have?", Classification.AI_LLM),
            ("Has Seyi tested agentic workflows?", Classification.AI_LLM),
            ("Has Seyi led enterprise automation programmes?", Classification.PRINCIPAL_QE),
            ("What is his Playwright and API testing experience?", Classification.PRINCIPAL_QE),
            ("Could he lead quality for an AI platform?", Classification.HYBRID),
            ("Tell me about Seyi.", Classification.UNKNOWN),
        ],
    )
    def test_labelled_examples(self, text, expected):
        result = classify_intent(text)
        assert result.classification == expected

    def test_bare_test_engineer_title_classifies_as_principal_qe(self):
        """Bug 5 (docs/bug-fix.md): "Test Engineer" (no "Principal") fell through to
        UNKNOWN and got the AI/LLM CV as the low-signal default, when a QE-track title
        should be recognised as Principal Quality Engineering directly."""
        result = classify_intent("Test Engineer")
        assert result.classification == Classification.PRINCIPAL_QE
        assert result.recommended == CVId.PRINCIPAL_QE_CV


class TestClassifyIntentBehaviour:
    def test_unknown_has_zero_confidence_and_no_recommendation(self):
        result = classify_intent("What's the weather like today?")
        assert result.classification == Classification.UNKNOWN
        assert result.confidence == 0.0
        assert result.recommended is None
        assert result.alternative is None

    def test_empty_text_is_unknown(self):
        result = classify_intent("")
        assert result.classification == Classification.UNKNOWN

    def test_ai_llm_recommendation_keeps_alternative_accessible(self):
        result = classify_intent("Tell me about DeepEval and RAGAS grounding evaluation.")
        assert result.classification == Classification.AI_LLM
        assert result.recommended == CVId.AI_LLM_CV
        assert result.alternative == CVId.PRINCIPAL_QE_CV

    def test_principal_qe_recommendation_keeps_alternative_accessible(self):
        result = classify_intent("Describe his Selenium and CI/CD test strategy leadership.")
        assert result.classification == Classification.PRINCIPAL_QE
        assert result.recommended == CVId.PRINCIPAL_QE_CV
        assert result.alternative == CVId.AI_LLM_CV

    def test_hybrid_keeps_both_ids_accessible(self):
        result = classify_intent(
            "Principal AI Quality Engineer role: LLM evaluation and SDET leadership."
        )
        assert result.classification == Classification.HYBRID
        assert result.recommended in (CVId.AI_LLM_CV, CVId.PRINCIPAL_QE_CV)
        assert result.alternative == alternative_cv_id(result.recommended)

    def test_more_matches_increase_confidence_but_stay_capped(self):
        weak = classify_intent("RAG evaluation.")
        strong = classify_intent(
            "RAG evaluation, hallucination, grounding, faithfulness, LLM-as-a-judge, "
            "agentic workflows, MCP tool-calling, DeepEval, RAGAS, LangChain, LangGraph."
        )
        assert weak.confidence < strong.confidence
        assert strong.confidence <= 0.95

    def test_reason_is_never_empty_when_classified(self):
        result = classify_intent("SDET automation framework experience")
        assert result.reason

    def test_classification_never_leaks_a_file_path_or_url(self):
        # The classifier's own output must never contain anything that looks like a
        # path or URL -- only the model-facing classification/confidence/reason.
        for text in (
            "RAG evaluation and hallucination testing",
            "Principal Test Engineer with CI/CD leadership",
            "Principal AI Quality Engineer, LLM and SDET",
            "unrelated small talk",
        ):
            result = classify_intent(text)
            assert "cvs/" not in result.reason
            assert "http" not in result.reason.lower()
            assert ".pdf" not in result.reason.lower()
