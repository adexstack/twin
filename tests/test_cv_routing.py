import dataclasses

import pytest

from cv_routing import (
    CV_PROFILES,
    CVS_DIR,
    Classification,
    CVId,
    InvalidCVIdError,
    classify_intent,
    confidence_band,
    other_cv_ids,
    resolve_cv_path,
)


class TestCVProfiles:
    def test_every_approved_cv_is_registered(self):
        assert set(CV_PROFILES) == {
            CVId.AI_LLM_CV,
            CVId.PRINCIPAL_QE_CV,
            CVId.DATA_QUALITY_CV,
        }

    def test_source_filenames_match_plan_section_3(self):
        assert CV_PROFILES[CVId.AI_LLM_CV].filename == "Seyi_Adedokun_AI_LLM_RAG_MCP_QA_Lead_CV.pdf"
        assert (
            CV_PROFILES[CVId.PRINCIPAL_QE_CV].filename
            == "Seyi_Adedokun_Senior_SDET_Principal_Test_Engineer_CV.pdf"
        )
        assert (
            CV_PROFILES[CVId.DATA_QUALITY_CV].filename
            == "Seyi_Adedokun_Data_Quality_Databricks_Test_Lead_CV.pdf"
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
        assert (
            CV_PROFILES[CVId.DATA_QUALITY_CV].download_name
            == "Seyi-Adedokun-Data-Quality-Databricks-Test-Lead-CV.pdf"
        )

    def test_each_profile_maps_to_its_own_single_profile_classification(self):
        seen = {profile.classification for profile in CV_PROFILES.values()}
        assert seen == {
            Classification.AI_LLM,
            Classification.PRINCIPAL_QE,
            Classification.DATA_QUALITY,
        }

    def test_alternatives_are_every_other_cv_and_never_the_recommendation(self):
        for cv_id in CVId:
            alternatives = other_cv_ids(cv_id)
            assert cv_id not in alternatives
            assert len(alternatives) == len(CV_PROFILES) - 1
            assert set(alternatives) | {cv_id} == set(CVId)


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

    def test_rejects_an_approved_id_whose_source_file_is_missing(self, monkeypatch):
        """The existence/containment check is the backstop for a corrupted registry: an
        id that is in the enum but whose file has gone must fail closed, not serve
        whatever the path happens to resolve to."""
        broken = dataclasses.replace(
            CV_PROFILES[CVId.AI_LLM_CV], filename="Definitely_Not_Present.pdf"
        )
        monkeypatch.setitem(CV_PROFILES, CVId.AI_LLM_CV, broken)
        with pytest.raises(InvalidCVIdError):
            resolve_cv_path(CVId.AI_LLM_CV.value)

    def test_rejects_traversal_even_if_it_would_resolve_inside_cvs_dir(self):
        # A same-directory reference must still be rejected: only the two exact
        # enum values are ever accepted, regardless of where they'd resolve to.
        traversal_id = f"../cvs/{CV_PROFILES[CVId.AI_LLM_CV].filename}"
        with pytest.raises(InvalidCVIdError):
            resolve_cv_path(traversal_id)


class TestConfidenceBand:
    def test_bands_bucket_the_raw_score(self):
        assert confidence_band(0.95) == "high"
        assert confidence_band(0.8) == "high"
        assert confidence_band(0.5) == "medium"
        assert confidence_band(0.4) == "medium"
        assert confidence_band(0.39) == "low"
        assert confidence_band(0.0) == "low"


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
            ("We need a Databricks ETL data quality lead.", Classification.DATA_QUALITY),
            ("Who validates our Delta Lake medallion layers?", Classification.DATA_QUALITY),
            ("Data pipeline reconciliation and lineage testing.", Classification.DATA_QUALITY),
            ("Tell me about Seyi.", Classification.UNKNOWN),
        ],
    )
    def test_labelled_examples(self, text, expected):
        result = classify_intent(text)
        assert result.classification == expected

    def test_bare_test_engineer_title_classifies_as_principal_qe(self):
        """Bug 5 (owner-reported): "Test Engineer" (no "Principal") fell through to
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
        assert result.alternatives == ()

    def test_empty_text_is_unknown(self):
        result = classify_intent("")
        assert result.classification == Classification.UNKNOWN

    def test_ai_llm_recommendation_keeps_alternative_accessible(self):
        result = classify_intent("Tell me about DeepEval and RAGAS grounding evaluation.")
        assert result.classification == Classification.AI_LLM
        assert result.recommended == CVId.AI_LLM_CV
        assert result.alternatives == other_cv_ids(CVId.AI_LLM_CV)

    def test_principal_qe_recommendation_keeps_alternatives_accessible(self):
        result = classify_intent("Describe his Selenium and CI/CD test strategy leadership.")
        assert result.classification == Classification.PRINCIPAL_QE
        assert result.recommended == CVId.PRINCIPAL_QE_CV
        assert result.alternatives == other_cv_ids(CVId.PRINCIPAL_QE_CV)

    def test_data_quality_recommendation_keeps_alternatives_accessible(self):
        result = classify_intent("Validate our Databricks Delta Lake ETL pipelines.")
        assert result.classification == Classification.DATA_QUALITY
        assert result.recommended == CVId.DATA_QUALITY_CV
        assert result.alternatives == other_cv_ids(CVId.DATA_QUALITY_CV)

    def test_hybrid_keeps_every_id_accessible(self):
        result = classify_intent(
            "Principal AI Quality Engineer role: LLM evaluation and SDET leadership."
        )
        assert result.classification == Classification.HYBRID
        assert result.recommended in set(CVId)
        assert result.alternatives == other_cv_ids(result.recommended)

    def test_every_classified_result_exposes_all_other_cvs(self):
        for text in (
            "RAG evaluation",
            "Test Engineer",
            "Databricks ETL",
            "Principal AI Quality Engineer with Databricks and LLM evaluation",
        ):
            result = classify_intent(text)
            assert len(result.alternatives) == len(CV_PROFILES) - 1
            assert result.recommended not in result.alternatives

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

    def test_broad_qe_terms_do_not_outvote_specific_data_quality_terms(self):
        """Before the third CV existed, `databricks` and `data testing` were Principal QE
        indicators, so a Databricks vacancy routed to the Principal QE CV. `quality` and
        `automation` are still QE indicators and both appear in "data quality
        automation" -- the recommendation must follow the specific terms, not the broad
        ones."""
        for text in (
            "Databricks ETL data quality automation",
            "data quality automation",
            "We need automation for our data quality checks in Databricks",
        ):
            assert classify_intent(text).recommended == CVId.DATA_QUALITY_CV, text

    def test_quality_inside_data_quality_is_not_a_separate_qe_signal(self):
        """A "data quality" match must not also count as a bare "quality" match for the
        Principal QE profile -- that is the same characters scored twice."""
        result = classify_intent("data quality")
        assert result.classification == Classification.DATA_QUALITY
        assert result.recommended == CVId.DATA_QUALITY_CV

    def test_standalone_quality_still_counts_for_principal_qe(self):
        """The subsumption rule must not silence a genuine standalone match -- this is
        the docs/PLAN.md section 14 HYBRID example and it depends on `quality` scoring."""
        result = classify_intent("Could he lead quality for an AI platform?")
        assert result.classification == Classification.HYBRID
        assert CVId.PRINCIPAL_QE_CV in {result.recommended, *result.alternatives}

    def test_scoring_is_deterministic_and_ties_break_on_declaration_order(self):
        text = "RAG evaluation and Databricks validation"
        first = classify_intent(text)
        assert all(classify_intent(text).recommended == first.recommended for _ in range(5))
        # One specific term each: the tie resolves to whichever profile is declared
        # first in CV_PROFILES, not to dict iteration luck.
        assert first.recommended == next(iter(CV_PROFILES))

    def test_repeated_terms_do_not_inflate_a_score(self):
        once = classify_intent("Databricks")
        many = classify_intent("Databricks Databricks Databricks Databricks")
        assert once.confidence == many.confidence
        assert once.recommended == many.recommended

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
