"""Privacy-aware analytics event boundary (docs/PLAN.md section 12).

A vendor-neutral internal boundary rather than a specific analytics provider — the
owner hasn't selected one, and `WORKFLOW.md` directs against inventing a vendor
integration. Swap `track_event`'s body for a real SDK call later without touching any
call site.

Only named events and an explicit allowlist of coarse metadata keys are accepted.
Never an email, CV content, raw job description, or conversation text — nothing here
should ever need those. A tracking failure must never propagate to the caller, since
every call site is inside a visitor- or recruiter-facing interaction.
"""

import json
import logging

logger = logging.getLogger("analytics")

# Every event name this app emits (docs/PLAN.md section 12's suggested list).
EVENTS = frozenset(
    {
        "download_cv_opened",
        "cv_category_selected",
        "job_description_submitted",
        "cv_recommended",
        "recommended_cv_downloaded",
        "alternative_cv_downloaded",
        "linkedin_clicked",
        "github_clicked",
        "contact_seyi_clicked",
    }
)

# Coarse routing/session metadata only — never raw visitor content.
ALLOWED_METADATA_KEYS = frozenset(
    {
        "session_id",
        "source",
        "category",
        "classification",
        "confidence_band",
        "recommended_cv",
        "alternative_cvs",
        "cv_id",
    }
)


def track_event(event: str, **metadata) -> None:
    try:
        if event not in EVENTS:
            logger.warning("Ignored unrecognised analytics event: %s", event)
            return
        disallowed = set(metadata) - ALLOWED_METADATA_KEYS
        if disallowed:
            for key in disallowed:
                metadata.pop(key, None)
            logger.warning(
                "Dropped disallowed analytics metadata keys for %s: %s", event, sorted(disallowed)
            )
        logger.info("analytics_event %s", json.dumps({"event": event, **metadata}))
    except Exception as exc:  # analytics must never break a visitor/recruiter flow
        logger.error("Analytics tracking failed for event %s: %s", event, exc)
