# Implementing `docs/PLAN.md` in YOLO mode

This is the operating guide for the maintenance roadmap. `docs/PLAN.md` defines the
product; this file defines how Claude Code executes it without repeated approval pauses.

> **If you have cloned this repository, read this first.** The workflow below describes
> how *this* project was built, on the owner's own machine. It is documentation, not a
> recommendation to run an agent unsupervised in your own checkout. Nothing here is
> required to run, test, or deploy the app — see the README for that.

## What YOLO means here

The permission-skipping mode below removes tool-approval prompts. Anthropic labels it
dangerous for good reason: an agent running under it can edit and delete files without
asking. Use it only in a repository you trust, with a clean working tree you can restore
from, and treat the deny rules in `.claude/settings.json` as guardrails rather than as a
substitute for review. The committed settings deliberately do **not** enable it by
default, so a fresh clone does not inherit it — it is opted into per session:

```bash
claude --dangerously-skip-permissions
```

YOLO mode authorises autonomous **local** implementation:

- reading and editing repository files;
- adding justified dependencies with `uv`;
- running offline tests, lint, formatting, coverage, and local app checks;
- fixing failures and continuing to the next implementation slice;
- updating documentation and the decision log.

It does not authorise reading secrets, fabricating career evidence, arbitrary downloads,
live/paid model evaluations, sending notifications, committing, pushing, deploying,
changing hosted services, deleting broad paths, or weakening security/privacy controls.
Those actions still require an explicit owner request.

Before starting, create a recoverable checkpoint yourself (a commit or backup) and make
sure unrelated working-tree changes are understood. Claude must preserve existing user
changes and must not use destructive Git commands to clean the tree.

## Source-of-truth order

1. The owner's current instruction
2. `docs/PLAN.md`
3. `CLAUDE.md`
4. Current decisions in `docs/DECISIONS.md`
5. Historical decisions and this workflow

The numbered headings in `docs/PLAN.md` are requirements, not the obsolete phases
mentioned in the historical decision log.

## Implementation slices

The slices are execution boundaries, not permission gates. Finish and verify each before
moving on, but continue automatically while no blocking condition exists.

### Slice 1 — Domain model and secure routing

Implement plan sections 3, 4, 7, 8, and 10:

- controlled classifications and confidence;
- deterministic, server-owned CV IDs and metadata;
- explicit-choice precedence and safe fallback behavior;
- fixed mapping to the two approved PDFs;
- traversal/unknown-ID rejection and friendly download names.

Prefer deterministic keyword/rule handling where it is reliable. If an LLM classifier
is used, validate its structured result and fall back safely; it never chooses a path.

### Slice 2 — Recruiter interactions and UI

Implement sections 2, 5, 6, 9, and 11:

- header Download CV and Contact Seyi actions;
- CV selection panel and job-description input;
- contextual recommendation actions in the chat experience;
- concise reason plus an always-visible alternative;
- footer links/actions without unnecessary duplication;
- accessible modal/panel behavior on desktop and mobile.

Keep the conversation primary and preserve the existing streaming/tool behavior.

### Slice 3 — Privacy-aware analytics

Implement section 12:

- named events for opens, choices, recommendations, downloads, contacts, and links;
- only coarse classification/confidence/source/primary-vs-alternative metadata;
- no email, CV content, raw job description, or conversation text;
- analytics failure isolated from user flows.

Use the existing stack or a small internal event boundary unless the owner has selected
an external analytics destination. Do not invent credentials or silently add a vendor.

### Slice 4 — Tests and adversarial validation

Implement section 14 and prove section 15:

- functional routing/download/action tests;
- labelled intent-routing cases, including hybrid and unknown;
- allowlist, traversal, prompt-injection, and untrusted-job-description tests;
- regression tests for streaming, tools, privacy, keyboard semantics, and mobile layout
  where automation can substantively verify them.

Run:

```bash
uv run pytest -q
uv run pytest -q --cov=. --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
```

Do not run tests marked `live` in YOLO mode. For manual browser checks that cannot be
proved in the current environment, report them as pending rather than claiming success.

### Slice 5 — README and handoff

Implement section 13 after the architecture is real:

- business objective, feature list, architecture diagram, stack, setup;
- screenshots only if they can be captured from the actual implementation;
- prompt/context strategy, evaluation approach, deployment, limitations, future work;
- CV deployment/allowlist process and privacy behavior.

Then audit all twelve acceptance criteria. Report each as passed, partial, or blocked
with evidence. Do not deploy or push unless separately requested.

## Autonomous loop

Use `/phase <slice>` to begin or resume. For each slice:

1. Read the applicable plan sections, `CLAUDE.md`, current decisions, source files, and
   tests.
2. Inspect `git status` and preserve unrelated/user changes.
3. State a concise working plan, then implement immediately.
4. Run the narrowest useful checks during development.
5. Run the slice verification; diagnose and repair failures.
6. Update documentation and append durable decisions.
7. Use `/verify-phase <slice>` for an adversarial review.
8. Continue to the next slice unless a blocking condition in `CLAUDE.md` applies.

Checkboxes are not currently embedded throughout `docs/PLAN.md`, so verification is
recorded in the implementation report and tests. Do not rewrite requirements merely to
make them easier to satisfy.

## Handling ambiguity

- Missing factual evidence: add `<!-- NEEDS EVIDENCE: ... -->`, avoid the unsupported
  claim, report it, and continue with unrelated work.
- Reversible technical ambiguity: choose the safest simple option, log the decision, and
  continue.
- External analytics provider absent: implement a vendor-neutral internal boundary and
  tests; do not invent a service.
- Plan conflicts with working code: preserve verified invariants, adapt the design, and
  record why.
- Irreversible, costly, public, or privacy-affecting choice: pause for the owner.

## Final handoff

The handoff must include:

- files and behavior changed;
- commands run and their actual results;
- acceptance criteria status;
- assumptions and `NEEDS EVIDENCE` items;
- manual checks still required;
- deployment/configuration steps for the owner.

Never present local implementation as deployed production behavior.
