"""Deterministic CV-routing domain model.

Owns the two controlled facts the rest of the app must never improvise:

1. Which two PDFs exist and what fixed, opaque ID each one is served under.
2. How recruiter text (a conversation excerpt or a pasted job description) maps to a
   classification.

The language model is never trusted with a file path, a URL, or a raw file selection —
per `docs/PLAN.md` section 10, it may only ever see/return the four controlled
classification values, a confidence score, and a short explanation. Classification itself
is pure, so it can be unit tested without hitting the network or the model. The only
side effect in this module is the per-process scratch directory created below for
friendly-named download copies.
"""

import re
import shutil
import tempfile
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

MODULE_DIR = Path(__file__).parent
CVS_DIR = (MODULE_DIR / "cvs").resolve()
# Per-process scratch directory for friendly-named download copies (see
# `friendly_download_path`) — deliberately outside `cvs/` so that directory stays
# exactly the two approved, version-controlled originals.
_DOWNLOAD_CACHE_DIR = Path(tempfile.mkdtemp(prefix="twin_cv_downloads_"))


class Classification(StrEnum):
    AI_LLM = "AI_LLM"
    PRINCIPAL_QE = "PRINCIPAL_QE"
    HYBRID = "HYBRID"
    UNKNOWN = "UNKNOWN"


class CVId(StrEnum):
    """Fixed, server-owned identifiers. These are the only two values that may ever
    reach `resolve_cv_path` — never a model- or visitor-supplied string."""

    AI_LLM_CV = "AI_LLM_CV"
    PRINCIPAL_QE_CV = "PRINCIPAL_QE_CV"


@dataclass(frozen=True)
class CVProfile:
    cv_id: CVId
    display_name: str
    filename: str  # source file in cvs/, approved and version controlled
    download_name: str  # friendly filename served to the recruiter
    supporting_text: str


CV_PROFILES: dict[CVId, CVProfile] = {
    CVId.AI_LLM_CV: CVProfile(
        cv_id=CVId.AI_LLM_CV,
        display_name="AI Quality & LLM Evaluation CV",
        filename="Seyi_Adedokun_AI_LLM_RAG_MCP_QA_Lead_CV.pdf",
        download_name="Seyi-Adedokun-AI-Quality-LLM-Evaluation-CV.pdf",
        supporting_text=(
            "Best suited to AI Quality Engineering, RAG evaluation, LLM testing, "
            "agentic workflow testing and AI-focused automation roles."
        ),
    ),
    CVId.PRINCIPAL_QE_CV: CVProfile(
        cv_id=CVId.PRINCIPAL_QE_CV,
        display_name="Principal Quality Engineering CV",
        filename="Seyi_Adedokun_Senior_SDET_Principal_Test_Engineer_CV.pdf",
        download_name="Seyi-Adedokun-Principal-Quality-Engineering-CV.pdf",
        supporting_text=(
            "Best suited to Principal Test Engineer, Test Lead, Test Architect, SDET "
            "and Quality Engineering Leadership roles."
        ),
    ),
}


def alternative_cv_id(cv_id: CVId) -> CVId:
    """The plan requires the non-recommended CV to always stay reachable."""
    return CVId.PRINCIPAL_QE_CV if cv_id is CVId.AI_LLM_CV else CVId.AI_LLM_CV


class InvalidCVIdError(ValueError):
    """Raised for any CV identifier that is not one of the two approved, fixed IDs."""


def resolve_cv_path(cv_id: str) -> Path:
    """Resolve a controlled CV ID to its approved PDF path.

    Only the two fixed `CVId` values are ever accepted — anything else (an unknown
    identifier, a path, a traversal attempt, model- or visitor-supplied text) is
    rejected. The resolved path is additionally checked to still live inside `cvs/`
    and to exist, so a corrupted mapping can never be used to escape the directory.
    """
    try:
        resolved_id = CVId(cv_id)
    except ValueError:
        raise InvalidCVIdError(f"Unknown or unapproved CV id: {cv_id!r}") from None

    profile = CV_PROFILES[resolved_id]
    path = (CVS_DIR / profile.filename).resolve()
    if path.parent != CVS_DIR or not path.is_file():
        raise InvalidCVIdError(f"Approved CV file missing or outside cvs/: {cv_id!r}")
    return path


def friendly_download_path(cv_id: str) -> Path:
    """Resolve `cv_id` (via `resolve_cv_path`'s full validation) and return a path to a
    copy named with the recommended recruiter-facing filename (docs/PLAN.md section 10),
    so the browser's download dialog shows a friendly name instead of the internal
    source filename. Cached per process; the copy is regenerated only if missing."""
    source = resolve_cv_path(cv_id)
    profile = CV_PROFILES[CVId(cv_id)]
    target = _DOWNLOAD_CACHE_DIR / profile.download_name
    if not target.is_file():
        shutil.copyfile(source, target)
    return target


# Root/stem terms rather than the exact multi-word phrases in docs/PLAN.md section 7 —
# recruiter questions paraphrase ("agentic workflows" for "Agentic AI"/"AI agent",
# "led enterprise automation programmes" for "Automation framework"), so matching on
# the head word catches the documented indicator family without requiring the exact
# phrase. Each pattern is a case-insensitive regex; \b is used for short/ambiguous
# tokens to avoid matching inside unrelated words.
AI_LLM_PATTERNS: tuple[str, ...] = (
    r"\bai quality\b",
    r"\bllm\b",
    r"\brag\b",
    r"\bgenerative ai\b",
    r"\bagentic\b",
    r"\bai agent\b",
    r"\bai platform\b",
    r"\bmcp\b",
    r"\btool[- ]calling\b",
    r"\bdeepeval\b",
    r"\bragas\b",
    r"\blangchain\b",
    r"\blanggraph\b",
    r"\bprompt evaluation\b",
    r"\bhallucination\b",
    r"\bgrounding\b",
    r"\bfaithfulness\b",
    r"\bretrieval evaluation\b",
    r"\bllm[- ]as[- ]a[- ]judge\b",
)

PRINCIPAL_QE_PATTERNS: tuple[str, ...] = (
    r"\bprincipal test engineer\b",
    r"\btest engineer\b",
    r"\btest lead\b",
    r"\bqa lead\b",
    r"\btest architect\b",
    r"\bsdet\b",
    r"\bquality engineering\b",
    r"\bquality\b",
    r"\bautomation\b",
    r"\bplaywright\b",
    r"\bselenium\b",
    r"\bpytest\b",
    r"\bapi testing\b",
    r"\bci[/ -]cd\b",
    r"\btest strategy\b",
    r"\buat\b",
    r"\bdatabricks\b",
    r"\bdata testing\b",
    r"\bfinancial crime\b",
)

_AI_LLM_REGEX = re.compile("|".join(AI_LLM_PATTERNS), re.IGNORECASE)
_PRINCIPAL_QE_REGEX = re.compile("|".join(PRINCIPAL_QE_PATTERNS), re.IGNORECASE)

CONFIDENCE_HIGH = 0.8
CONFIDENCE_LOW = 0.4


def _matches(regex: re.Pattern, text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(m.group(0).lower() for m in regex.finditer(text)))


def confidence_band(confidence: float) -> str:
    """Bucket a raw confidence score into a coarse band for analytics (docs/PLAN.md
    section 12) — the exact float is an internal routing detail, never surfaced to
    recruiters or logged verbatim in an analytics event."""
    if confidence >= CONFIDENCE_HIGH:
        return "high"
    if confidence >= CONFIDENCE_LOW:
        return "medium"
    return "low"


@dataclass(frozen=True)
class RoutingResult:
    classification: Classification
    confidence: float
    reason: str
    recommended: CVId | None
    alternative: CVId | None
    matched_ai_terms: tuple[str, ...]
    matched_qe_terms: tuple[str, ...]


def classify_intent(text: str) -> RoutingResult:
    """Classify recruiter text into one of the four controlled values.

    Deterministic keyword/rule matching, not an LLM call — reliable, testable, and
    incapable of returning anything but the controlled enum values (see
    docs/DECISIONS.md, Slice 1).
    """
    ai_terms = _matches(_AI_LLM_REGEX, text)
    qe_terms = _matches(_PRINCIPAL_QE_REGEX, text)
    ai_count, qe_count = len(ai_terms), len(qe_terms)

    if ai_count == 0 and qe_count == 0:
        return RoutingResult(
            classification=Classification.UNKNOWN,
            confidence=0.0,
            reason="No AI/LLM or Principal Quality Engineering signal was found in the text.",
            recommended=None,
            alternative=None,
            matched_ai_terms=(),
            matched_qe_terms=(),
        )

    if ai_count > 0 and qe_count > 0:
        # Any overlap is treated as HYBRID rather than trying to out-guess a close
        # call — the plan's core principle is to never hide the alternative CV, so
        # erring toward "surface both" on ambiguity is the safer default.
        recommended = CVId.AI_LLM_CV if ai_count >= qe_count else CVId.PRINCIPAL_QE_CV
        return RoutingResult(
            classification=Classification.HYBRID,
            confidence=0.5,
            reason=(
                "The role spans both AI/LLM evaluation and Principal Quality "
                "Engineering signals: "
                f"{', '.join(ai_terms)} alongside {', '.join(qe_terms)}."
            ),
            recommended=recommended,
            alternative=alternative_cv_id(recommended),
            matched_ai_terms=ai_terms,
            matched_qe_terms=qe_terms,
        )

    if ai_count > 0:
        return RoutingResult(
            classification=Classification.AI_LLM,
            confidence=min(0.5 + 0.15 * ai_count, 0.95),
            reason=(
                f"The text mentions {', '.join(ai_terms)}, which point to AI/LLM evaluation work."
            ),
            recommended=CVId.AI_LLM_CV,
            alternative=CVId.PRINCIPAL_QE_CV,
            matched_ai_terms=ai_terms,
            matched_qe_terms=(),
        )

    return RoutingResult(
        classification=Classification.PRINCIPAL_QE,
        confidence=min(0.5 + 0.15 * qe_count, 0.95),
        reason=(
            f"The text mentions {', '.join(qe_terms)}, which point to Principal "
            "Quality Engineering work."
        ),
        recommended=CVId.PRINCIPAL_QE_CV,
        alternative=CVId.AI_LLM_CV,
        matched_ai_terms=(),
        matched_qe_terms=qe_terms,
    )
