"""Deterministic CV-routing domain model.

Owns the two controlled facts the rest of the app must never improvise:

1. Which PDFs exist and what fixed, opaque ID each one is served under.
2. How recruiter text (a conversation excerpt or a pasted job description) maps to a
   classification.

The language model is never trusted with a file path, a URL, or a raw file selection —
per `docs/PLAN.md` section 10, it may only ever see/return the controlled classification
values, a confidence score, and a short explanation. Classification itself is pure, so it
can be unit tested without hitting the network or the model. The only side effect in this
module is the per-process scratch directory created below for friendly-named download
copies.

`CV_PROFILES` is the single source of truth: a profile carries its own display metadata,
its approved source filename, and the weighted keyword set that routes to it. Nothing in
this module assumes how many profiles exist, so adding or removing an approved CV is a
change to that mapping (plus `CVId` and `docs/PLAN.md` section 3) and nothing else.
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
# exactly the approved, version-controlled originals.
_DOWNLOAD_CACHE_DIR = Path(tempfile.mkdtemp(prefix="twin_cv_downloads_"))

# Keyword weights. "Quality" and "automation" appear in nearly every quality-engineering
# vacancy, and "quality" also matches *inside* "data quality" — so counting raw matches
# routes a purely data-quality role to the Principal QE CV. Broad terms therefore score
# less than profile-specific ones (docs/PLAN.md section 7).
BROAD = 0.5
SPECIFIC = 1.0


class Classification(StrEnum):
    AI_LLM = "AI_LLM"
    PRINCIPAL_QE = "PRINCIPAL_QE"
    DATA_QUALITY = "DATA_QUALITY"
    HYBRID = "HYBRID"
    UNKNOWN = "UNKNOWN"


class CVId(StrEnum):
    """Fixed, server-owned identifiers. These are the only values that may ever reach
    `resolve_cv_path` — never a model- or visitor-supplied string.

    Declaration order is the deterministic tie-break used when two profiles score
    equally, so it is behaviour, not cosmetics.
    """

    AI_LLM_CV = "AI_LLM_CV"
    PRINCIPAL_QE_CV = "PRINCIPAL_QE_CV"
    DATA_QUALITY_CV = "DATA_QUALITY_CV"


@dataclass(frozen=True)
class CVProfile:
    cv_id: CVId
    classification: Classification  # the single-profile value this CV is the answer to
    display_name: str
    focus: str  # noun phrase used in generated recommendation reasons
    filename: str  # source file in cvs/, approved and version controlled
    download_name: str  # friendly filename served to the recruiter
    supporting_text: str
    # (case-insensitive regex, weight) pairs. `\b` guards short or ambiguous tokens so
    # they cannot match inside unrelated words.
    keywords: tuple[tuple[str, float], ...]


CV_PROFILES: dict[CVId, CVProfile] = {
    CVId.AI_LLM_CV: CVProfile(
        cv_id=CVId.AI_LLM_CV,
        classification=Classification.AI_LLM,
        display_name="AI Quality & LLM Evaluation CV",
        focus="AI/LLM evaluation",
        filename="Seyi_Adedokun_AI_LLM_RAG_MCP_QA_Lead_CV.pdf",
        download_name="Seyi-Adedokun-AI-Quality-LLM-Evaluation-CV.pdf",
        supporting_text=(
            "Best suited to AI Quality Engineering, RAG evaluation, LLM testing, "
            "agentic workflow testing and AI-focused automation roles."
        ),
        # Root/stem terms rather than the exact multi-word phrases in docs/PLAN.md
        # section 7 — recruiter questions paraphrase ("agentic workflows" for
        # "Agentic AI"/"AI agent"), so matching on the head word catches the documented
        # indicator family without requiring the exact phrase.
        keywords=(
            (r"\bai quality\b", SPECIFIC),
            (r"\bllm\b", SPECIFIC),
            (r"\brag\b", SPECIFIC),
            (r"\bgenerative ai\b", SPECIFIC),
            (r"\bagentic\b", SPECIFIC),
            (r"\bai agent\b", SPECIFIC),
            (r"\bai platform\b", SPECIFIC),
            (r"\bmcp\b", SPECIFIC),
            (r"\btool[- ]calling\b", SPECIFIC),
            (r"\bdeepeval\b", SPECIFIC),
            (r"\bragas\b", SPECIFIC),
            (r"\blangchain\b", SPECIFIC),
            (r"\blanggraph\b", SPECIFIC),
            (r"\bprompt evaluation\b", SPECIFIC),
            (r"\bhallucination\b", SPECIFIC),
            (r"\bgrounding\b", SPECIFIC),
            (r"\bfaithfulness\b", SPECIFIC),
            (r"\bretrieval evaluation\b", SPECIFIC),
            (r"\bllm[- ]as[- ]a[- ]judge\b", SPECIFIC),
        ),
    ),
    CVId.PRINCIPAL_QE_CV: CVProfile(
        cv_id=CVId.PRINCIPAL_QE_CV,
        classification=Classification.PRINCIPAL_QE,
        display_name="Principal Quality Engineering CV",
        focus="Principal Quality Engineering",
        filename="Seyi_Adedokun_Senior_SDET_Principal_Test_Engineer_CV.pdf",
        download_name="Seyi-Adedokun-Principal-Quality-Engineering-CV.pdf",
        supporting_text=(
            "Best suited to Principal Test Engineer, Test Lead, Test Architect, SDET "
            "and Quality Engineering Leadership roles."
        ),
        keywords=(
            (r"\bprincipal test engineer\b", SPECIFIC),
            (r"\btest engineer\b", SPECIFIC),
            (r"\btest lead\b", SPECIFIC),
            (r"\bqa lead\b", SPECIFIC),
            (r"\btest architect\b", SPECIFIC),
            (r"\bsdet\b", SPECIFIC),
            (r"\bquality engineering\b", SPECIFIC),
            (r"\bplaywright\b", SPECIFIC),
            (r"\bselenium\b", SPECIFIC),
            (r"\bpytest\b", SPECIFIC),
            (r"\bapi testing\b", SPECIFIC),
            (r"\bci[/ -]cd\b", SPECIFIC),
            (r"\btest strategy\b", SPECIFIC),
            (r"\buat\b", SPECIFIC),
            (r"\biso 20022\b", SPECIFIC),
            (r"\bfinancial crime\b", SPECIFIC),
            (r"\bperformance testing\b", SPECIFIC),
            # Broad: present in almost every QE vacancy, and "quality" also matches
            # inside "data quality".
            (r"\bquality\b", BROAD),
            (r"\bautomation\b", BROAD),
        ),
    ),
    CVId.DATA_QUALITY_CV: CVProfile(
        cv_id=CVId.DATA_QUALITY_CV,
        classification=Classification.DATA_QUALITY,
        display_name="Data Quality & Databricks Test Lead CV",
        focus="data quality and Databricks",
        filename="Seyi_Adedokun_Data_Quality_Databricks_Test_Lead_CV.pdf",
        download_name="Seyi-Adedokun-Data-Quality-Databricks-Test-Lead-CV.pdf",
        supporting_text=(
            "Best suited to Data Quality Engineering, Databricks and ETL validation, "
            "data pipeline testing, SQL and transformation-logic checks, and data "
            "reconciliation roles."
        ),
        keywords=(
            (r"\bdata quality\b", SPECIFIC),
            (r"\bdatabricks\b", SPECIFIC),
            (r"\bdelta lake\b", SPECIFIC),
            (r"\bmedallion\b", SPECIFIC),
            (r"\bbronze\b", SPECIFIC),
            (r"\bsilver\b", SPECIFIC),
            (r"\bgold\b", SPECIFIC),
            (r"\betl\b", SPECIFIC),
            (r"\belt\b", SPECIFIC),
            (r"\bdata pipeline", SPECIFIC),
            (r"\bdata validation\b", SPECIFIC),
            (r"\bdata testing\b", SPECIFIC),
            (r"\bdata engineer", SPECIFIC),
            (r"\bdata warehouse\b", SPECIFIC),
            (r"\blakehouse\b", SPECIFIC),
            (r"\bdata reconciliation\b", SPECIFIC),
            (r"\breconciliation\b", SPECIFIC),
            (r"\bdata lineage\b", SPECIFIC),
            (r"\bschema drift\b", SPECIFIC),
            (r"\bsql check", SPECIFIC),
            (r"\bpyspark\b", SPECIFIC),
            (r"\bsql\b", BROAD),
        ),
    ),
}

_PROFILE_REGEXES: dict[CVId, tuple[tuple[re.Pattern, float], ...]] = {
    cv_id: tuple(
        (re.compile(pattern, re.IGNORECASE), weight) for pattern, weight in profile.keywords
    )
    for cv_id, profile in CV_PROFILES.items()
}


def other_cv_ids(cv_id: CVId) -> tuple[CVId, ...]:
    """Every approved CV *except* `cv_id`, in declaration order.

    The plan's core principle is that a recommendation must never hide an alternative,
    so this is what the UI renders alongside whatever was recommended.
    """
    return tuple(other for other in CV_PROFILES if other is not cv_id)


class InvalidCVIdError(ValueError):
    """Raised for any CV identifier that is not one of the approved, fixed IDs."""


def resolve_cv_path(cv_id: str) -> Path:
    """Resolve a controlled CV ID to its approved PDF path.

    Only the fixed `CVId` values are ever accepted — anything else (an unknown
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


CONFIDENCE_HIGH = 0.8
CONFIDENCE_LOW = 0.4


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
    # Every other approved CV, in declaration order. Never empty when `recommended` is
    # set: the plan forbids hiding an alternative.
    alternatives: tuple[CVId, ...]
    # Matched indicator terms per profile, for the "relevant strengths" line. Only
    # profiles that actually matched appear.
    matched_terms: dict[CVId, tuple[str, ...]]


def _score_all(text: str) -> dict[CVId, tuple[float, tuple[str, ...]]]:
    """Score every profile against `text`, returning total weight and matched terms.

    Matches are resolved across profiles before scoring, because indicator sets overlap
    *textually*: "data quality" matches the data-quality profile's `\\bdata quality\\b`
    and, over the same characters, the Principal QE profile's broad `\\bquality\\b`. Left
    alone that hands a purely data-quality vacancy a phantom Principal QE signal. A match
    strictly contained inside a longer match belonging to a different profile is
    therefore discarded — the longer, more specific phrase owns that span. A standalone
    "quality" (as in "lead quality for an AI platform") is subsumed by nothing and still
    counts.
    """
    spans: list[tuple[CVId, int, int, str, float]] = []
    for cv_id, regexes in _PROFILE_REGEXES.items():
        for regex, weight in regexes:
            for match in regex.finditer(text):
                spans.append((cv_id, match.start(), match.end(), match.group(0).lower(), weight))

    def subsumed(entry: tuple[CVId, int, int, str, float]) -> bool:
        cv_id, start, end, _, _ = entry
        return any(
            other_id is not cv_id
            and other_start <= start
            and end <= other_end
            and (other_end - other_start) > (end - start)
            for other_id, other_start, other_end, _, _ in spans
        )

    scores: dict[CVId, tuple[float, tuple[str, ...]]] = {}
    for cv_id in CV_PROFILES:
        kept = [entry for entry in spans if entry[0] is cv_id and not subsumed(entry)]
        # Weight each distinct term once, however many times it appears in the text.
        by_term = {term: weight for _, _, _, term, weight in kept}
        scores[cv_id] = (sum(by_term.values()), tuple(by_term))
    return scores


def classify_intent(text: str) -> RoutingResult:
    """Classify recruiter text into one of the controlled values.

    Deterministic weighted keyword matching, not an LLM call — reliable, testable, and
    incapable of returning anything but the controlled enum values (see
    docs/DECISIONS.md, Slice 1). Ties break on `CVId` declaration order, so the same
    text always produces the same recommendation.
    """
    scored = _score_all(text)
    matched = [(cv_id, total, terms) for cv_id, (total, terms) in scored.items() if total > 0]

    if not matched:
        return RoutingResult(
            classification=Classification.UNKNOWN,
            confidence=0.0,
            reason=(
                "No AI/LLM, Principal Quality Engineering or data-quality signal was "
                "found in the text."
            ),
            recommended=None,
            alternatives=(),
            matched_terms={},
        )

    # `sorted` is stable, so equal scores keep `CV_PROFILES` insertion order.
    ranked = sorted(matched, key=lambda entry: entry[1], reverse=True)
    recommended, _, top_terms = ranked[0]
    matched_terms = {cv_id: terms for cv_id, _, terms in ranked}

    if len(ranked) > 1:
        # Any real overlap is treated as HYBRID rather than trying to out-guess a close
        # call — the plan's core principle is to never hide an alternative CV, so erring
        # toward "surface them all" on ambiguity is the safer default. Which CV is
        # *recommended* still follows the weighted score.
        spans = "; ".join(
            f"{CV_PROFILES[cv_id].focus} ({', '.join(terms)})" for cv_id, _, terms in ranked
        )
        return RoutingResult(
            classification=Classification.HYBRID,
            confidence=0.5,
            reason=f"The role spans more than one of Seyi's profiles — {spans}.",
            recommended=recommended,
            alternatives=other_cv_ids(recommended),
            matched_terms=matched_terms,
        )

    profile = CV_PROFILES[recommended]
    return RoutingResult(
        classification=profile.classification,
        confidence=min(0.5 + 0.15 * len(top_terms), 0.95),
        reason=(f"The text mentions {', '.join(top_terms)}, which point to {profile.focus} work."),
        recommended=recommended,
        alternatives=other_cv_ids(recommended),
        matched_terms=matched_terms,
    )
