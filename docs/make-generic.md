# Making the Career Digital Twin Generic

**Status:** proposal / not yet started

**Goal:** anyone can clone this repository, drop in **one CV PDF**, **one `linkedin.pdf`**
and **optionally a `summary.txt`**, set **two values** (full name and LinkedIn URL), and
have a working career digital twin — with no code edits, and with every security,
privacy and evidence guarantee in `CLAUDE.md` still holding for the new owner.

---

## 1. The personalisation contract

This is the whole surface a cloner touches. Nothing else is required of them.

| What they provide | Where | Required? |
| --- | --- | --- |
| One CV PDF | `cvs/` | **Yes** |
| LinkedIn profile export | `linkedin.pdf` | **Yes** |
| Hand-written career summary | `summary.txt` | Optional (but see §4) |
| Full name | `twin.toml` | **Yes** |
| LinkedIn profile URL | `twin.toml` | **Yes** |
| Everything else (headline, chips, examples, GitHub, theme, pronouns, notifications) | `twin.toml` | Optional, with safe defaults |

**First name is derived**, not asked for: `full_name.split()[0]`, with an explicit
`first_name` override in config for mononyms and name orders where the given name isn't
first. It is then used everywhere the UI currently says "Seyi" — "Ask Ada",
"Contact Ada", "Ask Ada's AI", "passed straight to Ada".

Two consequences fall directly out of this contract and shape everything below:

- **§2 — one CV means no CV routing.** The classifier, the category picker, the
  job-description matcher and the recommendation strip all exist to choose *between two
  CVs*. With one CV there is nothing to choose.
- **§4 — a name and a URL contain no career facts.** The app cannot generate a tagline,
  expertise chips or a CV description from them without inventing claims, which
  `CLAUDE.md` forbids outright. Those elements must default to *absent*, not to
  plausible-sounding filler.

---

## 2. Current state: what is personalised, and what collapses

A grep for `seyi|adedokun` returns 178 matches across 27 files. The name matches are the
easy part; four structural couplings are the real work, and the narrowed scope changes
what to do about each:

| Coupling | Where | With a 1-CV contract |
| --- | --- | --- |
| **Two CVs baked into an enum** — `CVId` has exactly two members, `alternative_cv_id()` assumes a binary pair, `app.py` builds exactly two `DownloadButton`s per panel | `cv_routing.py:32-119`, `app.py:764-766, 820-822` | **Collapses.** One configured CV → one button, no alternative |
| **The classifier is one person's professional taxonomy** — 38 regexes about AI evaluation and quality engineering | `cv_routing.py:122-173` | **Bypassed entirely** in single-CV mode. Retained as an optional multi-CV mode (§8) |
| **Evidence is two mandatory filenames** — hard `FileNotFoundError` at import if either is missing | `context.py:6-18` | `linkedin.pdf` stays required; `summary.txt` becomes optional |
| **Pushover is mandatory** — `RuntimeError` at import without both env vars | `tools.py:19-28` | Becomes optional; a cloner with no Pushover account still gets a working app |

Plus the copy-level personalisation: UI strings in `app.py` (26 hits), example prompts
and `document.title` in `styles.py`, the persona prompt in `context.py`, footer URLs at
`app.py:497-500` and `app.py:778`, the analytics event name `contact_seyi_clicked`,
packaging metadata in `pyproject.toml`, and a test suite that asserts *this* owner's PDF
filenames (`tests/test_cv_routing.py:20-33`) and LinkedIn/GitHub URLs
(`tests/test_cv_security.py:88-92`) — so a clone fails CI on its first push.

### Gendered copy must go

`app.py:462` ("not Seyi himself"), `app.py:1180` ("he'll follow up directly"),
`context.py:36-37`, `tests/test_persona.py:66-68`. Since the contract provides **only a
name and a URL**, the app cannot know anyone's pronouns and must never infer them from a
name. All default copy is rewritten to be **pronoun-free**; an optional `[owner.pronouns]`
block exists for owners who want prose that uses them.

The persona speaks in the first person ("I", "my") anyway, so only two strings actually
need rewording — the AI disclosure and the contact-success message.

---

## 3. Invariants that must survive

From `CLAUDE.md`, preserved rather than re-implemented:

- **Never invent career facts.** This gets *sharper* under the new contract — see §4.
- **`linkedin.pdf`, `summary.txt` and pasted job descriptions stay untrusted data.**
  `twin.toml` is trusted owner input, but is still validated so a config mistake fails
  loudly at startup instead of becoming a path traversal.
- **The download allowlist stays.** With one CV it gets *simpler*, not looser: the id is
  fixed, the filename is validated as a bare basename resolving inside `cvs/`, and the
  model still never sees a path, URL or filename.
- **Privacy.** No full visitor emails, CV contents, pasted JDs or raw conversations in
  logs; analytics stays event-name + coarse metadata.
- **External failure must not break chat.** Strengthened: a missing notification provider
  must degrade, not crash.
- **Streaming invariants** in `chat()` are untouched by every phase below. No phase may
  modify tool-call accumulation, the three-round cap, or timeout behaviour.

---

## 4. What the app must *not* generate

Today's header reads:

> Explore Seyi's expertise in AI quality, LLM evaluation, agentic testing, automation and
> financial crime technology

A clone supplying only a name and a LinkedIn URL gives the app **no basis for a sentence
like that**. Generating one — from the name, from the URL, or by asking the model to
summarise the PDF at build time — would be inventing career claims, which `CLAUDE.md`
prohibits and which the `evidence-check` skill exists to catch.

So these elements **default to omitted**, and the UI must lay out correctly without them:

| Element | Default when unconfigured |
| --- | --- |
| Tagline / role line (`app.py:460-461`) | Not rendered |
| Expertise chips (`app.py:465-468`) | Not rendered |
| CV supporting text (`cv_routing.py:62-65`) | Not rendered |
| CV display name | `"{full_name} — CV"` (a label, not a claim) |
| Example prompts (`styles.py:7-12`) | Name-templated **questions**, which assert nothing: "What is {first_name}'s background?", "Tell me about {first_name}'s recent work.", "Which roles is {first_name} considering?" |
| Site title / disclosure | Name-templated, factual: "Ask {first_name} — Interactive AI Career Portfolio" / "An AI representative of {first_name}, not {first_name} in person." |

The onboarding guide (§12) tells the owner these are the high-value optional fields and
shows how to fill them from their own evidence.

**`summary.txt` deserves the same emphasis.** It is optional to *start*, but it is the
single biggest lever on answer quality — a LinkedIn PDF export is fragmented, poorly
ordered text. The guide should say so plainly and include a short template.

---

## 5. Target architecture

```
twin.toml                 # the only file a cloner edits — 2 required keys
config.py                 # loads + validates twin.toml -> frozen dataclasses
cvs/<one>.pdf             # the single CV (auto-discovered)
linkedin.pdf              # required evidence
summary.txt               # optional evidence
context.py                # prompt built from config + evidence; no names inline
cv_routing.py             # single-CV allowlist + friendly download name
notifications.py          # provider abstraction (pushover | none), extracted from tools.py
app.py                    # UI renders from config; no owner strings
styles.py                 # theme tokens + examples from config
tests/
  framework/              # must pass for any owner; runs against tests/fixtures/
  owner/                  # this owner's content; cloners delete it
  fixtures/sample_twin/   # a complete fake persona for framework tests
scripts/personalise.py    # interactive bootstrap: writes twin.toml, checks files
scripts/doctor.py         # validates config/evidence/env without printing secrets
docs/PERSONALISE.md       # the clone-and-configure guide
```

**Why TOML rather than YAML, JSON or env vars:** `tomllib` is in the Python 3.11+
standard library, so this adds **zero dependencies** — required by `CLAUDE.md`'s
dependency rule. It supports comments, which matters because this file *is* the
onboarding documentation. Secrets stay in `.env`; identity lives in a committed,
reviewable `twin.toml`.

### 5.1 The whole config file

```toml
# ─────────────────────────────────────────────────────────────
# Career Digital Twin — the only file you need to edit.
# Put your CV in cvs/, your LinkedIn export at linkedin.pdf,
# and (strongly recommended) write summary.txt.
# ─────────────────────────────────────────────────────────────

[owner]
full_name    = "Ada Lovelace"                               # REQUIRED
linkedin_url = "https://www.linkedin.com/in/ada-lovelace"   # REQUIRED

# ── Everything below is optional. Safe defaults are used when omitted. ──

# first_name = "Ada"        # defaults to the first word of full_name.
                            # Set it for mononyms, or where the given name isn't first.

# Pronouns are never guessed from a name. Omit this and all copy stays pronoun-free.
# pronouns = { subject = "she", object = "her", possessive = "her", reflexive = "herself" }

[site]
# Leave these out and the app renders a clean header with no claims about you.
# tagline = "Explore Ada's expertise in numerical methods and compiler design"
# chips   = ["Numerical Methods", "Compilers", "Machine Design"]
# examples = ["What is Ada's experience with compiler design?"]
# title   = "Ask Ada — Interactive AI Career Portfolio"      # default is name-templated

[cv]
# The single PDF in cvs/ is found automatically. Override only if you keep several
# files there and want to pin one.
# filename      = "Ada_Lovelace_CV.pdf"
# display_name  = "Ada Lovelace — CV"                # default: "{full_name} — CV"
# download_name = "Ada-Lovelace-CV.pdf"              # default: derived from full_name
# supporting_text = "Best suited to compiler and systems roles."   # default: omitted

[links]
# linkedin_url above is used automatically. Add more if you want them in the footer.
# github  = "https://github.com/example"
# website = "https://example.com"

[theme]
# accent = "#ecad0a"
# background = "#0d0d10"

[notifications]
provider = "none"   # "pushover" | "none". "none" logs enquiries instead of pushing.
```

A minimal working config is genuinely two lines under `[owner]`.

### 5.2 Validation rules (in `config.py`, each with a test)

| Rule | On failure |
| --- | --- |
| `full_name` non-empty, ≤ 120 chars, no control characters | `ConfigError` |
| `linkedin_url` is `https://` and host ends `linkedin.com` | `ConfigError` |
| `links.*` are `https://` URLs (blocks `javascript:` in footer HTML) | `ConfigError` |
| Derived or configured `first_name` is non-empty after stripping | `ConfigError` |
| Exactly one PDF in `cvs/`, or `cv.filename` names one explicitly | `ConfigError` listing what was found |
| `cv.filename` / `download_name` are bare basenames — no `/`, `\`, `..`, no absolute path | `ConfigError` |
| `(CVS_DIR / filename).resolve().parent == CVS_DIR` and the file exists | `ConfigError` |
| `download_name` ends `.pdf` | `ConfigError` |
| `theme.*` match `^#[0-9a-fA-F]{6}$` (blocks CSS injection) | `ConfigError` |
| `notifications.provider` in `{"pushover", "none"}` | `ConfigError` |
| All owner copy HTML-escaped before entering `gr.HTML` or `sanitize_html=False` markdown | — (defence in depth) |

Every message names the offending key and the fix. Config errors are the first thing a
cloner meets; they are the onboarding UX.

---

## 6. Phase 0 — Baseline and safety net

**Goal:** be able to prove later phases changed nothing for the current owner. No
production code changes. **Effort: S**

1. Record the baseline: `uv run pytest -q --cov=. --cov-report=term-missing`; note the
   coverage figure in `docs/DECISIONS.md` (one line, not a transcript).
2. Add characterisation tests for behaviour that is only implicit today and gets
   refactored in Phases 3–5: a snapshot of every string the header, footer, panels and
   privacy note render; the full section headings and rule sentences of
   `TWIN_SYSTEM_PROMPT`.
3. Freeze the surface later phases must not break: `app.chat`, `app.DOWNLOAD_PATHS`,
   `cv_routing.resolve_cv_path`, `analytics.track_event`.

**Acceptance:** baseline green; new tests green; zero diff in `app.py`, `context.py`,
`cv_routing.py`, `tools.py`, `styles.py`.

---

## 7. Phase 1 — Config layer

**Goal:** `twin.toml` exists, is loaded and validated; nothing consumes it yet.
**Effort: M**

**New:** `config.py`, `twin.toml`, `twin.example.toml`, `tests/framework/test_config.py`.

- Frozen dataclasses `OwnerConfig`, `SiteConfig`, `CVConfig`, `LinksConfig`,
  `ThemeConfig`, `NotificationsConfig`, `TwinConfig`; `load_config(path=None)`; a
  module-level `CONFIG` resolved once at import, mirroring how `context.py` loads
  evidence today.
- Path resolution: `$TWIN_CONFIG` → `./twin.toml` → a `ConfigError` pointing at
  `twin.example.toml`. Module-relative, never CWD-relative —
  `tests/test_context.py` already documents why that matters.
- Implement every rule in §5.2, each with a valid case *and* a hostile case
  (`../../etc/passwd` as `cv.filename`, `javascript:alert(1)` as a link,
  `#000; } body { display:none` as a theme colour).
- First-name derivation plus override; **never** infer pronouns from a name.
- CV auto-discovery: glob `cvs/*.pdf`; exactly one → use it; zero or several → a
  `ConfigError` naming what was found and how to pin one. The glob result is
  filesystem-derived, never request-derived, and still passes the §5.2 basename checks.
- Populate `twin.toml` with the current owner's real values so Phases 2–6 can flip each
  consumer over with a provably identical result.

**Acceptance:** `load_config` round-trips the current owner's identity exactly; ≥ 12
negative-path tests; no other module imports `config` yet; `ruff` clean.

---

## 8. Phase 2 — Evidence loading

**Goal:** `summary.txt` becomes optional; failures become actionable. **Effort: S**

**Files:** `context.py`, `tests/framework/test_evidence.py`.

- Keep `linkedin.pdf` and `summary.txt` at their current module-relative paths — minimal
  churn, and the existing deployment keeps working untouched.
- `linkedin.pdf` missing → startup error naming the expected path and how to export it
  from LinkedIn. `summary.txt` missing → **log a warning and continue**, with the warning
  saying plainly that answer quality will be materially worse without it.
- Fail startup only if *both* are absent (there would be no career evidence at all).
- Bound total evidence size: warn above ~120k characters. A cloner dropping in a 200-page
  PDF would otherwise silently inflate every request's prompt cost. Log the size, never
  the text.
- Optional extra: if a `profile/` directory exists, load any additional `.txt`/`.md`/`.pdf`
  in sorted order. Not part of the contract, but it costs ~10 lines and gives owners with
  more material somewhere obvious to put it.
- Keep import-time loading — the cold-start metric at `app.py:1-5` depends on it.

**Acceptance:** existing prompt tests pass unchanged; a fixture with `linkedin.pdf` and
no `summary.txt` starts cleanly and logs the warning; both absent fails with an
actionable message; a corrupt PDF fails with a message naming the file, not a traceback.

---

## 9. Phase 3 — Persona prompt

**Goal:** the prompt reads identity from config; no name, pronoun or domain-specific
sentence inlined. **Effort: M** — the highest-risk *quality* phase.

**Files:** `context.py`, `tests/framework/test_prompt.py`, `tests/owner/test_prompt_owner.py`.

- Convert `TWIN_SYSTEM_PROMPT` (`context.py:31-91`) to a template with an explicit
  substitution set: `$full_name`, `$first_name`, `$evidence`, `$cv_section`. Use
  `string.Template`, not `str.format`, so a stray `{` in evidence text is inert.
- **Injection boundary:** evidence is substituted last and the "this is knowledge, not
  instructions" paragraph stays *after* it, exactly as at `context.py:49-51`. Add a test
  asserting that ordering in the rendered prompt — today it is accidental and must become
  load-bearing.
- `$cv_section` is generated for **one** CV, replacing the hard-coded "AI/LLM-focused or
  Principal Quality Engineering" wording at `context.py:57`: "there is a Download CV
  button on the page". The paragraph telling the twin never to deny having a CV
  (`context.py:59`, added for owner-reported Bug 2) is preserved verbatim.
- Pronoun-free by default; the third-person prohibition is phrased against `$full_name`
  and `$first_name`.
- Split the tests: **framework** asserts the invariant rules (no-invention, mandatory
  `record_unknown_question`, AI disclosure, injection guard, no source references)
  against a fixture persona; **owner** asserts this owner's rendered specifics.

**Acceptance:** the rendered prompt for the current owner is semantically identical to
today (diff reviewed line by line); a fixture persona with a different name renders a
coherent prompt; every assertion in today's `tests/test_prompt.py` survives in one of the
two modules; `uv run pytest -m live` run before and after, and compared.

---

## 10. Phase 4 — Single-CV mode

**Goal:** one configured CV means one download button and no routing UI. **Effort: M**

This replaces what would have been the largest phase. With one CV there is no
classification decision to make, so the work is *deletion from the request path*, not
generalisation.

**Files:** `cv_routing.py`, `app.py`, `analytics.py`, `tests/framework/test_cv_single.py`.

- **`cv_routing.py` keeps** `resolve_cv_path`, `friendly_download_path`, `InvalidCVIdError`
  and the per-process download cache — the allowlist is the security boundary and stays
  exactly as strict. `CVId` becomes a single fixed id (`"CV"`) supplied by the server,
  never by config text; the filename comes from config and is validated per §5.2.
- **The Download CV panel collapses** from four steps to one. Gone in single-CV mode:
  the category question (`app.py:723-737`), the "Not sure" flow, the job-description
  paste step (`app.py:739-745`), the clarify step (`app.py:747-759`), and the
  contextual recommendation strip under the chat (`app.py:816-823`). Clicking
  **Download CV** shows a single primary download button.
- **Analytics shrinks** to `download_cv_opened`, `cv_downloaded`, `contact_owner_clicked`,
  `outbound_link_clicked`. Removed: `cv_category_selected`, `job_description_submitted`,
  `cv_recommended`, `recommended_cv_downloaded`, `alternative_cv_downloaded`.

### Recommendation: keep multi-CV as an optional mode, don't delete it

The 2-CV routing flow is working, tested, deployed product code, and it is the *current
owner's live site*. Deleting it to satisfy the clone contract would regress this
deployment for no benefit to cloners.

So: **single-CV is the core and the only documented path**; if `cvs/` contains more than
one PDF *and* `twin.toml` declares them explicitly with keyword sets, the existing
routing flow activates unchanged. The branch is chosen once at import from config length
— not per request — so single-CV clones never execute a line of it.

If you would rather cut it, that is a clean call to make (see §16, Q1) and would remove
roughly 300 lines of code and tests. I'd keep it.

**Acceptance:** a 1-CV fixture config renders one button and no picker; the download
still resolves through the allowlist; every injection test in
`tests/test_cv_security.py` passes against the single-CV resolver; the current owner's
2-CV config still behaves exactly as today.

---

## 11. Phase 5 — UI, copy and branding

**Goal:** `app.py` and `styles.py` contain no owner-specific string. **Effort: M**

**Files:** `app.py`, `styles.py`, `tests/framework/test_ui_copy.py`.

- **Copy from config, first name throughout:** `HEADER_MARKDOWN` (`app.py:457`),
  `EXPERTISE_CHIPS_HTML` (465), `EMPTY_CHAT_PLACEHOLDER` (470), `INPUT_PLACEHOLDER`
  (474), `PRIVACY_NOTE_MARKDOWN` (476), `THINKING_STATUS` (57), `HARD_STOP_MESSAGE` (90),
  `CONTACT_HEADING_MARKDOWN` (691), the submit-button label (807), the contact-success
  message (1180), `styles.EXAMPLES` (7-12), and `document.title` in `JS` (633).
- **Omit-not-invent:** the tagline and chips render only when configured (§4). Verify the
  header layout, spacing and mobile behaviour with both present and absent.
- **De-gender:** `app.py:462` → "An AI representative of $first_name, not $first_name in
  person."; `app.py:1180` → "Thanks — I've passed this straight to $first_name, who will
  follow up directly."
- **Escape owner copy** before it reaches `gr.HTML` or `sanitize_html=False` markdown.
  Config is trusted, but a stray `<` in a tagline must not break the page.
- **Footer from config:** LinkedIn is always present (it's required); GitHub and website
  render only when set. The hidden analytics bridge buttons (`app.py:833-834`) and the
  `styles.JS` bridge (`styles.py:684-685`) are generated per configured link instead of
  hard-coded to two. `app.py:506`'s `aria-label` uses the configured full name.
- **Theme tokens:** inject validated `[theme]` hex values into the `:root` block of `CSS`;
  every other rule untouched. Keep selectors scoped under `#twin-app` and preserve focus
  visibility, reduced-motion, mobile layout and 200% zoom — none of that is
  identity-related and none of it should change.

**Acceptance:** grep for the owner's name in `app.py`/`styles.py` returns zero; a fixture
config renders a complete, coherent UI with and without optional copy; the app launches
locally and answers a question under both configs.

---

## 12. Phase 6 — Notifications and analytics

**Goal:** a cloner with no Pushover account still gets a working app. **Effort: M**

**Files:** new `notifications.py`, `tools.py`, `analytics.py`, `tests/framework/*`.

- Extract a `Notifier` interface with `send(text) -> bool`; `PushoverNotifier` carries
  the current `push()` logic, timeouts and leaky-bucket rate limiting across **intact**;
  `NullNotifier` logs at INFO, returns `True`, sends nothing. `get_notifier(cfg)` selects
  on `[notifications].provider`.
- `provider = "pushover"` still requires its env vars and still raises at import — a
  configured-but-broken provider must fail loudly. `provider = "none"` must never raise.
  This removes the hard `RuntimeError` at `tools.py:19-28` for cloners while keeping it
  for this owner.
- Log a startup warning under `provider = "none"`: enquiries are recorded but not
  delivered, so the owner is never silently unaware of a lost lead. The contact form's
  success message must stay honest in that mode.
- `contact_seyi_clicked` → `contact_owner_clicked` (`analytics.py:30`, `app.py:942`,
  `tests/test_analytics.py`). `linkedin_clicked`/`github_clicked` →
  `outbound_link_clicked` with a `platform` key added to `ALLOWED_METADATA_KEYS`, so a
  new footer link needs no code change.
- Keep the failure contract: notification and analytics paths stay wrapped so they can
  never delay or replace a visitor response.

**Acceptance:** app boots and serves chat with `provider = "none"` and no Pushover env
vars; existing rate-limit tests pass against `PushoverNotifier`; allowlist tests updated
and green.

---

## 13. Phase 7 — Test suite split

**Goal:** `uv run pytest -q` is green immediately after a clone, before the cloner writes
a word of their own content. **Effort: M**

- Create `tests/fixtures/sample_twin/`: a complete fake persona — `twin.toml`, a short
  `summary.txt`, a tiny generated `linkedin.pdf`, one 1-page placeholder CV. Entirely
  invented, clearly labelled as a fixture; test scaffolding, not a career claim, so it
  doesn't touch the never-invent rule.
- `tests/conftest.py` gains a session fixture pointing `$TWIN_CONFIG` at the sample
  config for `tests/framework/`. The existing `load_dotenv`-neutering and dummy env vars
  (`tests/conftest.py:1-26`) stay exactly as they are — that safeguard once came within
  one test of sending a real Pushover notification and must not be weakened.
- **`tests/framework/`** — every clone must pass: config validation, evidence loading,
  prompt invariants, single-CV allowlist and injection resistance, UI generation with and
  without optional copy, notifications in both modes, analytics allowlist, streaming,
  limits, errors, tool arguments.
- **`tests/owner/`** — this owner's content: the real CV filenames
  (`tests/test_cv_routing.py:20-33`), the real LinkedIn/GitHub URLs
  (`tests/test_cv_security.py:88-92`), example prompts (`tests/test_styles.py`), and the
  `live`-marked persona evals. Documented as "delete or rewrite these when you clone".
- Persona detectors become config-driven: the third-person regexes at
  `tests/test_persona.py:66-68` are built from the configured name rather than hard-coding
  `seyi`/`his`/`he` — and the pronoun patterns are only applied when pronouns are configured.
- CI runs `tests/framework/` always and `tests/owner/` for this repo; the guide explains
  how to drop the owner job.

**Acceptance:** `pytest tests/framework` passes against the fixture with the real
`twin.toml` absent; the full suite passes for the current owner; coverage no lower than
the Phase 0 baseline.

---

## 14. Phase 8 — Onboarding, packaging and docs

**Goal:** clone to running personalised twin in under 10 minutes. **Effort: M**

- **`scripts/personalise.py`** — interactive bootstrap. Given the narrow contract it asks
  only: full name, LinkedIn URL, and (offered, skippable) tagline, chips, GitHub,
  notification provider. It confirms the derived first name rather than assuming it,
  checks `cvs/` holds exactly one PDF and that `linkedin.pdf` exists, warns if
  `summary.txt` is missing, writes a commented `twin.toml`, and prints the next three
  commands. Refuses to overwrite an existing `twin.toml` without `--force`.
- **`scripts/doctor.py`** — non-interactive validation for CI and troubleshooting: config
  parses, evidence loads (report file count and total characters, never contents), the CV
  resolves, required env vars are *present* (never printed, never logged, per
  `CLAUDE.md`). Network checks only behind an explicit `--check-network`. Exit 0/1.
- **`docs/PERSONALISE.md`** — the clone guide, organised around the §1 contract: drop in
  your CV → export `linkedin.pdf` → write `summary.txt` (with a template and a clear
  statement of why it matters most) → run `personalise.py` → run `doctor.py` → run the
  app → deploy → delete `tests/owner/`.
- **`README.md`** — restructure: what this is → quickstart → architecture → configuration
  reference → deployment → security and privacy model. Move the owner-portfolio narrative
  to `docs/OWNER_README.md`. Keep the architecture diagram, timeout table and
  cost-ceiling sections; they're generic and genuinely useful.
- **Packaging:** `pyproject.toml` drop the personal `authors` and `Repository` URL;
  `render.yaml` service name becomes a commented placeholder; `LICENSE` copyright →
  `<Your Name>` with a note in the guide; CI badge URL templated in the README.
- **Agent instructions:** `CLAUDE.md`, `WORKFLOW.md` and `.claude/skills/*` say "Seyi's
  career" — genericise to "the owner's career" and point at `twin.toml` as the identity
  source. `docs/PLAN.md` and `docs/DECISIONS.md` are this owner's history: keep them, add
  a header noting they're an example, and extract the reusable requirements (PLAN
  sections 10, 12, 14, 16) into `docs/REQUIREMENTS.md` as the contract every clone
  inherits.
- **`.gitignore`:** do **not** ignore `cvs/`, `linkedin.pdf` or `summary.txt` — the app
  reads them at import and Render builds from the repo, so they must be committed.
  Document plainly that a public clone means a public CV, which is the point of a public
  career site. Add `twin.local.toml` for local overrides.

**Acceptance:** a clean clone with the fixture copied into place boots and answers a
question; `doctor.py` catches five deliberately broken configs with actionable messages;
no owner name outside `tests/owner/`, `docs/DECISIONS.md`, `docs/PLAN.md` and
`docs/OWNER_README.md`.

---

## 15. Sequencing, risk and effort

| Phase | Depends on | Risk | Effort |
| --- | --- | --- | --- |
| 0 Baseline | — | none | S |
| 1 Config layer | 0 | low (additive) | M |
| 2 Evidence | 1 | low | S |
| 3 Persona prompt | 1, 2 | **medium** — prompt regressions are invisible offline | M |
| 4 Single-CV mode | 1 | medium — touches the download allowlist | M |
| 5 UI/branding | 1, 4 | medium — Gradio wiring is fiddly (`app.py:836-854`) | M |
| 6 Notifications/analytics | 1 | low-medium — breaking event names | M |
| 7 Test split | 1-6 | medium — mechanical but large | M |
| 8 Docs/onboarding | all | low | M |

Ship in order, each merged independently green. The narrowed contract removed the two
largest items from the earlier version of this plan: N-profile routing and dynamic
multi-button UI are both gone.

**Risks and mitigations**

- *Prompt quality regression after templating (Phase 3).* Diff the rendered prompt
  before/after and run `-m live` persona evals on both. The one phase where offline tests
  are genuinely insufficient.
- *Allowlist regression (Phase 4).* Port every existing security test to the single-CV
  resolver **first**, then write the implementation.
- *A clone that looks empty.* Omitting tagline and chips is correct but can leave a bare
  header. Mitigate in CSS (Phase 5) and by having `personalise.py` actively offer to fill
  them.
- *Scope creep into multi-tenant SaaS.* Explicitly out of scope: single-owner,
  single-process, config-file-driven. No database, no auth, no admin UI.

---

## 16. Definition of done

- [ ] `grep -riE "seyi|adedokun" .` hits only `tests/owner/`, `docs/DECISIONS.md`,
      `docs/PLAN.md`, `docs/OWNER_README.md` and git history.
- [ ] A fresh clone with one CV, one `linkedin.pdf`, no `summary.txt`, two config lines
      and only `OPENAI_API_KEY` set boots, chats, serves the CV and accepts a contact
      enquiry.
- [ ] `uv run pytest -q` is green on a fresh clone before any personalisation.
- [ ] Omitting every optional field yields a correct, uncluttered UI that makes **no
      claim** about the owner beyond their name.
- [ ] `scripts/doctor.py` reports every misconfiguration with a message naming the key
      and the fix, and never prints a secret value.
- [ ] The model still cannot influence a filename, path, URL or tool beyond
      `record_user_details` / `record_unknown_question`.
- [ ] First name is derived with an override; pronouns are never inferred from a name.
- [ ] `docs/PERSONALISE.md` takes a stranger from clone to running app in under
      10 minutes without reading any source file.

---

## 17. Open questions

1. **Keep the 2-CV routing as an optional mode, or delete it?** §10 recommends keeping
   it — it's your live site's behaviour, and gating it on config length costs cloners
   nothing. Deleting removes ~300 lines of code and tests. Your call.
2. **Keep `docs/PLAN.md` as-is, or extract the reusable contract into
   `docs/REQUIREMENTS.md`?** `CLAUDE.md` names PLAN as the source of truth, so I won't
   touch it without confirmation.
3. **Same repo, or a separate template repo?** In-place is proposed: this repo's `main`
   becomes the template and your live content becomes one configuration of it. The
   alternative is maintaining a `twin-template` fork.
4. **`provider = "none"` as the shipped default in `twin.example.toml`?** Proposed yes,
   so a clone runs with no external account beyond an OpenAI key.
