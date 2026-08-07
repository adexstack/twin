# Decision log

`docs/PLAN.md` is the active roadmap. Entries referring to old numbered phases record
implemented history; they are not pending instructions and do not override the current
plan.

Add only durable, non-obvious choices. Format:

`YYYY-MM-DD — Decision — Why — Plan section or execution slice`

## Current roadmap decisions

- 2026-08-07 — The three-CV panel was verified from the served Gradio config (six
  `DownloadButton`s, the `twin-cv-pick-data` picker) rather than by clicking through it:
  the Gradio/Starlette/Python-3.14 SSE issue recorded below still blocks every event
  handler locally, including ones this change never touched (`Contact Seyi` fails
  identically). `queue/join` returns 200 and no handler runs. Recorded so the click-path
  and the real file download are known to be *unverified* live, not assumed working —
  Sections 3 and 5
- 2026-08-07 — Where the refreshed CVs and the pre-existing `summary.txt` disagreed on a
  career fact, the refreshed CVs won: the K2 Integrity end date is April 2026 (both
  updated CVs) rather than May 2026, and the title is "Director – UAT & Hands-on Quality
  Engineering Lead" (owner-confirmed). Recorded because the twin's spoken facts and the
  PDFs it hands out must not contradict each other, and the date change was not
  separately confirmed by the owner — Evidence refresh
- 2026-08-07 — Generalised CV routing from a hard-coded pair to an N-profile registry
  (`CVProfile.keywords`, `other_cv_ids`, `RoutingResult.alternatives`) when the owner
  added a third approved CV — the binary shape (`alternative_cv_id`, a single
  `alternative` field, two `DownloadButton`s per panel) would have had to be undone for
  any fourth profile, and the allowlist is equally strict over three ids as two;
  `resolve_cv_path` and `friendly_download_path` were deliberately left untouched —
  Sections 3, 7, and 10
- 2026-08-07 — Classification scores weighted keyword matches (broad terms 0.5, profile-
  specific terms 1.0) instead of counting them — `quality` and `automation` are Principal
  QE indicators that also match inside "data quality automation", so an unweighted count
  routed data-quality vacancies to the wrong CV; weighting is the smallest deterministic
  fix that keeps the classifier free of a model call — Section 7
- 2026-07-28 — Execute the recruiter-conversion roadmap autonomously in the five
  implementation slices defined in `WORKFLOW.md` — removes obsolete approval/session
  gates while retaining verification boundaries and explicit pauses for evidence,
  secrets, destructive actions, live services, and deployment — All sections
- 2026-07-28 — Treat CV selection as a controlled server-side domain: the model returns
  classification/confidence/reason only and code maps fixed IDs to the two approved PDFs
  — prevents prompt injection and path traversal from influencing downloads — Sections
  7, 8, and 10
- 2026-07-28 — Historical “out of scope” decisions remain useful implementation context
  but cannot defer a requirement in the new plan — prevents the completed legacy roadmap
  from silently overriding current product intent — All sections
- 2026-07-28 — Introduced `cv_routing.py` as a pure, side-effect-free domain module
  (fixed `CVId`/`Classification` enums, `CV_PROFILES` metadata, `resolve_cv_path`,
  `classify_intent`) rather than routing CVs from prompt text or letting an LLM choose a
  path — matches `CLAUDE.md`'s "small, deterministic module" rule and lets Slice 1's
  security/accuracy properties be unit tested without any model or network call —
  Slice 1
- 2026-07-28 — `classify_intent` uses deterministic keyword/root-term regex matching
  instead of an LLM classifier, per `WORKFLOW.md`'s stated preference where rule-based
  matching is reliable — indicator phrases from `docs/PLAN.md` section 7 are matched on
  their head word/root (e.g. `agentic`, `automation`, `quality`) rather than the exact
  multi-word phrase, so paraphrased recruiter questions ("led enterprise automation
  programmes") are still classified correctly; verified against the full labelled
  dataset in section 14 — Slice 1
- 2026-07-28 — Any text producing at least one match in both the AI/LLM and Principal QE
  keyword sets is classified `HYBRID` (no minimum-overlap or ratio threshold) — the
  plan's core principle is to never hide the alternative CV, so erring toward "surface
  both" on any real ambiguity is the safer default; confidence is fixed at 0.5 (medium)
  for this path — Slice 1
- 2026-07-28 — Found `tests/test_prompt.py::test_prompt_never_exposes_personal_contact_details`
  and `tests/test_styles.py::test_agentic_ai_example_prompt_is_offered` already failing
  against `context.py`/`styles.py` before any Slice 1 work began (pre-existing state on
  `dev`, unrelated to CV routing). Confirmed with the owner that the example-prompt
  wording drift is cosmetic (test updated to match current copy) and, more
  significantly, that the current prompt's offer to share Seyi's own email with an
  interested visitor is the intended, current behaviour — this supersedes Phase 8's
  "never expose personal email/home town" rule rather than being an accidental
  regression. Renamed the guarding test to
  `test_prompt_may_offer_personal_email_to_interested_visitors` to assert the new
  behaviour instead of the old one — outside PLAN.md scope, fixed to keep the baseline
  suite green before Slice 1 verification
- 2026-07-28 — Low-signal/no-match CV recommendations now default to the Principal
  Quality Engineering CV (was the AI/LLM CV) — owner rule (owner-reported Bug 5):
  "when unsure, always make Principal Quality Engineering CV the default"; also added a
  bare `test engineer` keyword to `cv_routing.PRINCIPAL_QE_PATTERNS` so an unqualified
  "Test Engineer" title classifies directly instead of falling through to this default —
  `docs/PLAN.md` section 4/8, `cv_routing.py`
- 2026-07-28 — Removed the footer's "Download CV" and "Contact Seyi" buttons (owner
  instruction) — they remain available from the header, so no recruiter action is lost;
  updated `docs/PLAN.md` section 2's footer UI placement to match (footer now lists only
  LinkedIn/GitHub) since it previously prescribed the removed buttons — `app.py`,
  `styles.py`, `docs/PLAN.md` section 2

## Pre-publication decisions (2026-07-30)

- 2026-07-30 — `handle_tool_calls` now binds arguments against the tool's signature
  before calling it, returning a `{"recorded": False, "reason": ...}` tool result on a
  mismatch instead of letting `TypeError` escape. Root cause of the owner-reported "Can I
  have your contact?" failure: the visitor is asking for Seyi's details and has given no
  email, so the model called `record_user_details` with the required `email` missing;
  `tool(**arguments)` raised, `chat()`'s catch-all turned it into
  `FRIENDLY_ERROR_MESSAGE`, and the visitor lost the whole answer. Binding is validated
  separately from execution so a genuine failure inside a tool body still propagates
  rather than being mislabelled as bad arguments — `tools.py`,
  `tests/test_tool_arguments.py`
- 2026-07-30 — Paired that defensive fix with the actual trigger: the tool description
  and system prompt both treated "wants to get in touch" as sufficient reason to record
  details, without distinguishing a visitor *asking for* Seyi's contact from one
  *supplying* their own. Both now state that the email is mandatory, must be quoted from
  what the visitor wrote, and that a request for Seyi's details is answered directly with
  no tool call. The defensive fix alone would have left the model burning a wasted round
  on every such question — `tools.py`, `context.py`

- 2026-07-30 — Deleted `docs/bug-fix.md` and its screenshot attachment ahead of making
  the repository public — the file was raw working notes that advertised two then-open
  defects and contained draft salary-negotiation wording. The five bugs it recorded are
  preserved where they matter, as regression tests and inline rationale comments, now
  cited as "owner-reported Bug N" rather than pointing at a deleted file. For the record:
  Bug 1 replies ended by offering to repackage the answer; Bug 2 the twin denied it could
  share a CV; Bug 3 the CV dialog's Close button did not dismiss the panel; Bug 4
  compensation answers drifted into location/citizenship; Bug 5 an unqualified "Test
  Engineer" title routed to the AI/LLM CV instead of Principal QE — pre-publication pass
- 2026-07-30 — Removed the three `NEEDS EVIDENCE` markers from `summary.txt` rather than
  leaving them in a public repository — they are invisible in the rendered chat but
  plainly visible on GitHub, where they read as the owner's own annotations about which
  career claims lack backing. No career claim was added or changed; only the unresolved
  questions were dropped — pre-publication pass
- 2026-07-30 — Converted the 64 malformed pseudo-table rows in this file's archive
  section (lines starting with `|` but with no closing pipe and no header separator) into
  bullets — they rendered as a mangled table on GitHub. The genuine four-row table at the
  top of the archive is unchanged — pre-publication pass
- 2026-07-30 — Licensed the source under MIT with an explicit carve-out reserving all
  rights over the personal career content (`cvs/*.pdf`, `linkedin.pdf`, `summary.txt`) —
  a portfolio repository needs a licence to be reusable, but the CVs are not reusable
  material — pre-publication pass

---

## Historical technical decisions

| Decision | Rationale |
| --- | --- |
| Use uv with `pyproject.toml` and `uv.lock` | Provides reproducible dependency management. |
| Use Gradio for the web interface | Keeps the UI compact and Python-native. |
| Keep career sources in text and PDF files | Separates profile evidence from application logic. |
| Keep integrations in `tools.py` | Isolates external side effects from chat orchestration. |

The entries below preserve the original phase labels because they explain the code that
exists today. Read them as an archive, not as execution instructions.

- Keep Chat Completions rather than migrating to the Responses API — Keeps the streaming rewrite focused; migration is a separate, later decision — Phase 3
- Inject the full profile into every request instead of adding retrieval — Six-page source is small enough that RAG adds cost and failure modes without benefit; revisit if the corpus grows — Phase 1
- Pin all dependencies exactly — `styles.py` targets Gradio internal selectors, so a minor upgrade can silently break the UI — Phase 7
- 2026-07-27 — Used `linkedin.pdf` as the primary evidence source for the `summary.txt` rewrite rather than asking for all facts fresh — it already contained 16+ years of employer history, metrics, and toolkit as an existing project file; team-transformation/hiring scope and escape-rate metrics were carried as `NEEDS EVIDENCE` markers until the 2026-07-30 pre-publication pass resolved them — Phase 1
- 2026-07-27 — Resolved a location conflict between `summary.txt` and the `linkedin.pdf` contact header, and an employment-status conflict (K2 Integrity's stated end date of May 2026 had already passed), by asking the owner directly rather than picking a source — Phase 1
- 2026-07-27 — Declared `httpx` as a direct dependency (`uv add httpx`, `>=0.28.1,<1`) rather than relying on it transitively via openai/gradio — the OpenAI client's explicit `httpx.Timeout` config imports it directly, so an undeclared transitive dependency would be fragile — Phase 2
- 2026-07-27 — Introduced stdlib `logging` (module-level `basicConfig`) in place of `print()`, ahead of Phase 4's structured logging — needed a foundation to log internally without exposing stack traces or PII to visitors — Phase 2
- 2026-07-27 — On Pushover failure, `record_user_details`/`record_unknown_question` return `{"recorded": False, "reason": ...}` instead of the prior hardcoded `"OK"` — the chat turn must still complete, but the tool result should not lie about whether the owner was actually notified — Phase 2
- 2026-07-27 — `tools.handle_tool_calls` now accepts plain dicts in the OpenAI wire shape (`{"id", "type", "function": {"name", "arguments"}}`) instead of SDK `ChatCompletionMessageToolCall` objects — this is what the streaming accumulator in `app.py` reconstructs from chunk deltas, and it's also the exact shape the API expects back in `messages` on the next round, so one representation serves both — Phase 3
- 2026-07-27 — Malformed tool-call argument JSON is caught inside `handle_tool_calls` (not in `chat()`) and turned into a `{"recorded": False, "reason": "malformed arguments"}` tool result instead of raising — keeps the existing round loop as the single recovery path, so the model can respond gracefully without a special-cased branch in the streaming code — Phase 3
- 2026-07-27 — Deferred a checked-in `pytest` suite to Phase 7 per user decision; Phase 3's chunk-accumulation, malformed-JSON, multi-tool-call, and round-cap behavior were verified with a non-committed scratch script instead — avoids adding a dependency mid-phase against CLAUDE.md's "ask first" rule while still substantively verifying the logic — Phase 3
- 2026-07-27 — `chat()` now yields `FRIENDLY_ERROR_MESSAGE` before returning if a round ends with `finish_reason != "tool_calls"` and zero content was ever produced — adversarial review found that without this, the generator's only yield was `THINKING_STATUS`, which Gradio then persists as that turn's assistant history entry, leaking UI status text into the model's message list on the next visitor turn — Phase 3
- 2026-07-27 — "Render cold-start time" is approximated in-process as "this is the first request served since process start," with `startup_duration_ms` measured from a `time.monotonic()` call placed as the literal first executable line of `app.py` (before the `context` import, which parses the PDF) — the actual container/process boot happens before any of our code runs, so this can only report our own import/startup cost, not Render's boot time; documented as an approximation rather than a literal Render metric — Phase 4
- 2026-07-27 — Per-request metrics are logged as a single JSON blob via `logger.info("chat_metrics %s", json.dumps(metrics))` inside a `finally` block, rather than adopting a structured-logging library — stdlib `json` was already a proven pattern in `tools.py`, and a `finally` block guarantees the line is emitted on every exit path (success, round-limit fallback, exception, or generator close on client disconnect) without a new dependency — Phase 4
- 2026-07-27 — `status` uses four values (`success`, `timeout`, `error`, `round_limit_exceeded`) rather than the plan's literal three (`success`/`timeout`/`error`) — hitting the tool-call round cap is a distinct, diagnostically useful outcome from a generic error, and `round_limit_exceeded` still reads as a non-success status; `error_type` carries the exception class name for the `error`/`timeout` cases — Phase 4
- 2026-07-27 — Read each round's stream on a background `threading`/`queue` worker instead of converting to `asyncio`/`AsyncOpenAI` — a plain `for chunk in stream` blocks on the socket read with no way to interrupt it on a schedule, but going async would also force `tools.py`'s synchronous Pushover `requests.post` calls (made mid-tool-call, inside `chat()`) onto an async path to avoid blocking Gradio's single event loop for every concurrent visitor — a much bigger change than this phase needs — Phase 5
- 2026-07-27 — Hard stop at 35s, TTFT owner-alert threshold at 10s, total-response owner-alert threshold at 30s, cold-start grace of +15s on the hard-stop and TTFT thresholds only (not the total-response one), and a 60s alert-aggregation window — exact values within the plan's ranges, chosen with the user rather than guessed — Phase 5
- 2026-07-27 — Owner alerts use a leaky-bucket rate limiter in `tools.send_rate_limited_alert`: the first breach per category per 60s window pushes immediately, later breaches in the same window are only counted, and the count is folded into the next push's message once the window rolls over — satisfies both "don't send dozens of pushes for one incident" and "alert when a threshold is repeatedly breached" from a single mechanism — Phase 5
- 2026-07-27 — The visitor-facing hard stop only stops `chat()` from waiting; it does not forcibly abort the OpenAI SDK's blocked socket read on the worker thread (a `stream.close()` from the main thread is attempted but is best-effort and may not unblock an in-flight read). The worker thread is daemonized so it cannot block process exit — Phase 5
- 2026-07-27 — Kept the pre-Phase-3 precedent of a non-committed scratch verification script (`verify_phase5.py`, in the scratchpad, not the repo) rather than adding `pytest` mid-phase, per the same Phase 3 decision to defer a checked-in suite to Phase 7 — Phase 5
- 2026-07-27 — Adversarial verification of Phase 5 found the `APITimeoutError` handler called `send_rate_limited_alert(...)` before `yield FRIENDLY_ERROR_MESSAGE`, so a slow/blocking Pushover call delayed delivery of the visitor-facing error message on exactly the path this phase exists to make faster. Fixed by moving the alert call after the yield — the error text now reaches the visitor immediately; the alert's cost lands after the visible yield, off the critical path (confirmed by test: 0ms to receive the message vs the alert's own duration afterward) — Phase 5
- 2026-07-27 — Wrapped the bare `gr.ChatInterface(...)` in `gr.Blocks` with a single `gr.Column(elem_id="twin-app")` root, and gave the Chatbot/Textbox their own `elem_id`s (`twin-chatbot`, `twin-textbox`) — every custom CSS rule now targets `#twin-app`/`#twin-chatbot` instead of bare `button`/`input`/`.block`, so our styling can no longer bleed onto a Gradio system dialog or the API-docs panel — Phase 6
- 2026-07-27 — Discovered live (via browser DOM inspection, not by reading the compiled bundle) that the installed Gradio 6.20.0 Chatbot wrapper carries no `.chatbot` class at all — the pre-Phase-6 CSS's `.chatbot`-prefixed rules (frame background/border, label hiding, placeholder color) had silently never matched anything. Replaced with `#twin-chatbot` — Phase 6
- 2026-07-27 — Kept the latency status text inline in the chat bubble (Phase 5's existing behavior) rather than adding a second, separate status-line component as `docs/PLAN.md`'s layout literally lists — a second output would require changing `chat()`'s generator signature, which is out of scope for a presentation-only phase and risks the Phase 3/5 streaming invariants — Phase 6
- 2026-07-27 — Footer links to `https://www.linkedin.com/in/seyi-a-006a90166` (extracted from the existing `linkedin.pdf` project file, not invented) and `https://github.com/adexstack` (supplied directly by the user in this phase's planning conversation) — Phase 6
- 2026-07-27 — Gave gold-filled controls (primary submit button) a blue `:focus-visible` outline instead of the default gold — found live during verification that a gold outline on an already-gold button was nearly indistinguishable, defeating the point of a focus indicator — Phase 6
- 2026-07-27 — Could not verify real keyboard Tab-order navigation, OS-level `prefers-reduced-motion`, or literal 200% browser zoom in this session — the browser automation tool's simulated Tab key never moved DOM focus, and there's no exposed control for forcing media-feature emulation or true page zoom. Substituted `element.focus()` + `:focus-visible` matching (caught the gold-on-gold bug above) and a halved-viewport proxy for zoom (606px, no overflow) instead; reduced-motion and the stop button's live mid-stream appearance remain genuinely unverified and are left unchecked in `docs/PLAN.md` rather than falsely ticked — Phase 6
- 2026-07-27 — Added `pytest`/`pytest-cov` as a `[dependency-groups] dev` group via `uv add --dev` (user-approved) — kept test-only tooling out of the runtime `dependencies` list so production installs don't pull it in — Phase 7
- 2026-07-27 — Tightened `gradio>=6.20.0,<7` to `gradio~=6.20.0` — the loose upper bound (`<7`) still allowed any 6.x minor bump, which is exactly what could silently break `styles.py`'s Gradio-internals CSS selectors; `~=6.20.0` locks to the 6.20.x patch series — Phase 7
- 2026-07-27 — `requirements.txt` was already absent from the working tree before this phase started (confirmed via `git log --all -- requirements.txt`: two old commits touched it, neither is reachable from the current history) — the plan's "delete it" task required no action, just confirmation — Phase 7
- 2026-07-27 — Render's build command (`curl -LsSf https://astral.sh/uv/install.sh | sh && source $HOME/.local/bin/env && uv sync --frozen`), start command (`python app.py`), and Python runtime (3.12) were confirmed directly with the project owner rather than inferred — this is dashboard configuration with no in-repo representation (no `render.yaml`), so I could only document it in README, not verify or change it myself — Phase 7
- 2026-07-27 — Tests set required env vars (`PUSHOVER_USER`, `PUSHOVER_TOKEN`, `OPENAI_API_KEY`) as module-level code in `tests/conftest.py`, not inside a fixture — both `tools.py` and `app.py`'s OpenAI client validate these at import time, so the values must exist before pytest imports any test module, not just before a test function runs — Phase 7
- 2026-07-27 — Added an autouse `block_real_network_calls` fixture in `tests/conftest.py` that replaces `requests.post` with a function that raises — a safety net so any test that exercises Pushover but forgets to mock it fails loudly instead of silently sending a real push notification using whatever `.env` happens to be present locally — Phase 7
- 2026-07-27 — `openai.chat.completions.create` is faked directly (via `monkeypatch.setattr(app.openai.chat.completions, "create", ...)` returning a small `FakeStream`/`SimpleNamespace` test double in `tests/fakes.py`) rather than mocking at the HTTP layer (e.g. `respx`) — `chat()` only ever touches these objects by attribute access, so a duck-typed double is enough and avoids a new test-HTTP-mocking dependency — Phase 7
- 2026-07-27 — Timeout/rate-limit tests raise the exception directly from the faked `create()` call rather than only via the worker-thread queue path — both are valid trigger points in the real SDK, and the synchronous-raise path exercises the exact same `except` clauses in `chat()`; one test (`test_error_mid_stream_still_yields_friendly_message`) additionally raises from the fake stream's `__iter__` to cover the `_pump_stream` background-thread error-relay path specifically — Phase 7
- 2026-07-27 — Deferred an automated "prompt behaviour on unknown/off-topic questions" test — that requires a live OpenAI call to actually verify model behavior, which doesn't belong in an automated suite (cost, flakiness). `tests/test_prompt.py` instead statically asserts the current system prompt contains the "never make up an answer, record the question" instruction; true behavioral verification stays manual, same as Phase 1/6's live checks — Phase 7
- 2026-07-27 — `tests/test_env.py` proves the missing-env-var startup failures by monkeypatching `dotenv.load_dotenv` to a no-op before `importlib.reload`-ing `tools`/`app` — without this, `load_dotenv(override=True)` would re-read the developer's real local `.env` on reload and silently restore the env vars the test had just deleted, defeating the test — Phase 7
- 2026-07-27 — Added `[tool.pytest.ini_options] pythonpath = ["."]` to `pyproject.toml` — pytest's default import-mode only adds `tests/` (the first parent directory without `__init__.py`) to `sys.path`, not the repo root, so `import app` / `import tools` / `import context` from test files would otherwise fail — Phase 7
- 2026-07-27 — Adversarial review of Phase 7 found that `tools.py`/`app.py`'s own `load_dotenv(override=True)` calls silently overwrote `conftest.py`'s dummy env vars with the developer's real local `.env` content, and one test (`test_error_mid_stream_still_yields_friendly_message`) skipped mocking `tools.push` — only a leaky-bucket rate-limiter's incidental state from a sibling test running first prevented a real Pushover push with real credentials from firing. Fixed by replacing `dotenv.load_dotenv` with a permanent no-op at `conftest.py` module scope (not per-test via `monkeypatch`, which doesn't reliably cover module-level import-time calls) before setting env vars, and switching those env vars from `setdefault` to direct assignment — no real `.env` or pre-existing shell env var can reach the test process now, regardless of test order — Phase 7
- 2026-07-27 — README's "Implementation" and "Privacy and data handling" sections both falsely claimed the system prompt already treats profile documents as reference data rather than instructions — that's Phase 8's unstarted task. Reworded both to describe current state and point at Phase 8, rather than implementing the missing prompt instruction now, which would have started Phase 8 work unsolicited — Phase 7
- 2026-07-27 — Fixed the remaining order-dependency in `tests/test_env.py::test_missing_openai_api_key_raises_at_import` by moving `import app`/`import tools` to module level instead of inside the test function — guarantees the first import of each happens during that file's own collection with valid dummy env vars, rather than relying on another test file having already imported `app` first. Verified standalone, full-suite, and with collection order reversed — Phase 7
- 2026-07-27 — Extracted `linkedin.pdf` directly during Phase 8 investigation and found that a LinkedIn profile export carries a "Contact" header block of personal details into the system prompt verbatim, with no prior instruction against repeating them — added an explicit prompt rule not to echo those details back to visitors, directing contact requests through the existing `record_user_details` tool instead (one-directional: visitor → Seyi). General lesson: treat any profile export as carrying more PII than the visible body text — Phase 8
- 2026-07-27 — Kept the exact substrings `"never make up an answer"`, `"record the question"`, and `"you are an ai"` verbatim in the rewritten `TWIN_SYSTEM_PROMPT` (on single unwrapped lines) so the pre-existing static assertions in `tests/test_prompt.py` kept passing without needing to be rewritten, not just extended — Phase 8
- 2026-07-27 — Verified Phase 8's three behavioral rules (declines unstated facts, resists prompt injection, no unsolicited contact requests) with live calls to `app.chat()` against the real OpenAI API rather than a mocked test, since these are model-behavior claims a static assertion can't prove — same precedent as Phase 1's live recruiter-question check and Phase 7's decision to leave prompt-behavior testing manual — Phase 8
- 2026-07-27 — Phase 9's "make the text 'ASK SEYI'S AI' be in a chat bubble" turned out to describe the *submit button label* (`submit_btn="Ask Seyi's AI"`, rendered uppercase by the `#twin-app button` CSS), not a heading or the chat panel — clarified with the owner rather than guessed, and implemented as a rounded pill with a `::after` tail; `#twin-chatbot` separately got the stronger border colour to address the phase's actual stated complaint that the chat wasn't distinguishable from the landing page — Phase 9
- 2026-07-27 — Phase 9's "remove the privacy section as it is too verbose" was not implemented as written — it conflicts with `CLAUDE.md`'s hard rule that a privacy notice stays visible wherever contact details are captured. Condensed to one line with the box removed instead, on the owner's decision — Phase 9
- 2026-07-27 — Found two pre-existing WCAG AA contrast failures while doing Phase 9's "better colour contrast" task: gold links on the light-mode background (1.81:1) and white text on the blue user bubble (3.06:1). Fixed by adding `--twin-link` (gold in dark, `#7a5800` in light) and `--twin-blue-bubble` (`#17708f`), keeping `--twin-blue` as the non-text accent so chip borders and hovers are unchanged — Phase 9
- 2026-07-27 — The unanswered-question backstop matches on the answer text with curly apostrophes folded to straight (`’` → `'`) before comparison — the model emits U+2019, so a literal `"doesn't specify"` check would have missed every real occurrence, which is the exact failure the owner reported — Phase 9
- 2026-07-27 — Both Phase 9 notifications (session-start and the unanswered-question backstop) fire from `chat()`'s `finally` block rather than inline, for the same reason the Phase 5 alerts do: a slow Pushover call must not sit on the critical path ahead of the visitor's response. The backstop is additionally gated on `status == "success"` so our own `FRIENDLY_ERROR_MESSAGE`/`HARD_STOP_MESSAGE` can never be reported to the owner as the twin declining to answer — Phase 9
- 2026-07-27 — Session-start alerts go through the existing leaky-bucket limiter rather than pushing once per session unconditionally (owner's decision) — a traffic spike collapses to one push and the suppressed count still carries the session tally. Accepted limitation: clearing the chat or reloading the page resets Gradio's history and therefore counts as a new session — Phase 9
- 2026-07-27 — `notify_unanswered_question` is a separate function in `tools.py` rather than a parameter on `record_unknown_question` — adding a `source` argument would either alter the tool's JSON schema or expose a parameter the model can see but must not set — Phase 9
- 2026-07-27 — Added an autouse `recorded_pushes` fixture to `tests/conftest.py` replacing `tools.push` with a recorder: now that every `chat()` call emits a session-start alert, any test driving `chat()` at all reaches Pushover, and requiring each one to remember its own mock reintroduces exactly the footgun Phase 7's review found. `block_real_network_calls` and the `load_dotenv` neutering both stay, so the real-credential guarantee is unchanged. `tests/test_tools.py` captures `REAL_PUSH` at import time for the one test that exercises `push` itself — Phase 9
- 2026-07-27 — Also made `tools._alert_state` reset per-test via an autouse fixture — Phase 7's review found one order-dependent failure caused by that module-level dict leaking between tests; clearing it removes the whole class of bug rather than the single instance — Phase 9
- 2026-07-28 — Built the Download CV panel, contextual recommendation strip, and
  Contact Seyi panel as plain in-flow `gr.Group`/`gr.Column` sections toggled by
  `visible=True/False`, not a fixed-position/JS-managed modal — Gradio has no built-in
  focus trap and this repo's existing CSS/JS is already documented elsewhere as
  fragile; an in-flow panel stays keyboard- and screen-reader-navigable with zero new
  JS. All CV downloads use `cv_routing.friendly_download_path`, which copies the
  approved PDF (validated via the same `resolve_cv_path` allowlist as Slice 1) to a
  per-process temp directory under its PLAN-section-10 friendly filename — verified
  live that the browser download uses the friendly name with byte-identical content —
  Slice 2
- 2026-07-28 — All Gradio event handlers return an explicit positional tuple matching
  their `outputs=` list (via a small `_to_outputs` helper), never a bare
  component-keyed dict — found live that a dict return only reliably propagated every
  key when it covered *all* declared outputs; a smaller/partial dict (e.g.
  `close_cv_panel`'s single-key dict, or `open_contact_panel`'s two-key dict against a
  two-item outputs list) silently dropped some updates client-side even though the
  server-side call succeeded. Reproduced independently of any dict-size theory by
  switching every handler in this file to the same one-item-per-declared-output tuple
  shape — Slice 2
- 2026-07-28 — Mid-slice, the dev server's `/gradio_api/queue/data` SSE endpoint began
  failing with a 503 (Starlette `create_collapsing_task_group`/`sse_stream` 404-then-
  500 traceback) on every click, in this exact venv (Gradio 6.20.0, Starlette 1.3.1,
  Python 3.14.4). Reproduced the identical failure in a from-scratch, zero-custom-code
  minimal `gr.Blocks` app on a separate port, including with `demo.queue()` called
  explicitly — this is a pre-existing environment/dependency-version incompatibility,
  not a defect introduced by this slice's code, and downgrading Starlette/Python is out
  of scope without the owner's explicit approval. Functional correctness for the
  flows built after this point (Close button fix, contextual chat strip, contact-form
  submission) rests on unit tests against the underlying pure functions and static
  review of the Gradio wiring, not a repeated live click-through — flagged as a pending
  manual check rather than claimed as verified — Slice 2
- 2026-07-28 — Implemented analytics as a vendor-neutral internal boundary
  (`analytics.py`, `logger.info("analytics_event %s", ...)`) rather than a third-party
  SDK — the owner hasn't selected a provider, and `WORKFLOW.md` directs against
  inventing one. `track_event` enforces both an event-name allowlist and a metadata-key
  allowlist (session_id/source/category/classification/confidence_band/
  recommended_cv/alternative_cv/cv_id only) and swallows its own exceptions, so a
  logging failure or an accidental future call site passing raw visitor text can never
  break the visitor/recruiter flow or leak into the log stream — Slice 3
- 2026-07-28 — Confidence is bucketed to `high`/`medium`/`low` (`cv_routing.
  confidence_band`, reusing the existing `CONFIDENCE_HIGH`/`CONFIDENCE_LOW`
  thresholds) before it ever reaches an analytics event — the plan says confidence is
  an internal detail that should not normally be shown to recruiters; logging the raw
  float felt like the same category of over-exposure even though the audience differs
  — Slice 3
- 2026-07-28 — `session_id_state = gr.State(value=lambda: uuid.uuid4().hex[:8])` — per
  `gr.State`'s own documented behaviour, a callable default is invoked fresh "whenever
  the app loads," i.e. once per browser session, not once at Blocks-build time; this
  is what makes the id usable to distinguish sessions in the analytics stream at all
  — Slice 3
- 2026-07-28 — `linkedin_clicked`/`github_clicked` needed a bridge: the footer icons
  are plain `<a>` tags inside a `gr.HTML` block (Phase 9's existing, since-verified
  layout), which has no Gradio click event of its own. Added two invisible `gr.Button`
  targets (`twin-linkedin-track`/`twin-github-track`) and a small `styles.py` JS
  listener that forwards a real anchor click to the matching hidden button, rather
  than restructuring the footer into Button components and risking the fragile,
  already-tuned footer CSS — Slice 3
- 2026-07-28 — The contextual chat recommendation strip's `cv_recommended` event only
  fires when the analysed visitor message actually changes (tracked via a
  `reco_last_analysed_state` `gr.State`), not on every `.change()` firing of the
  Chatbot component — the Chatbot's value mutates on every streamed token of the
  assistant's reply, which would otherwise fire dozens of duplicate events for one
  user turn — Slice 3
- 2026-07-28 — `_download_context`/`_emit_cv_recommended` (in `app.py`) were placed at
  module level rather than nested inside the Gradio-wiring closure, matching Slice 2's
  precedent for `explicit_selection`/`inferred_recommendation` — neither touches a
  Gradio component, so keeping them free functions makes them directly unit testable
  — Slice 3
- 2026-07-28 — Rewrote README.md against docs/PLAN.md section 13's exact structure
  (Business Objective, Key Features, Architecture, Stack, Setup, Screenshots, Prompt
  Strategy, Evaluation, Deployment, Limitations, Future Enhancements) rather than
  patching the old Phase-1-era README — the audience and scope changed from "explain
  the chatbot" to "explain the recruiter-conversion product," and section 13 names
  specific subsections the old README didn't have — Slice 5
- 2026-07-28 — Left the README's Screenshots section as explicit "pending manual
  capture" text rather than embedding images or inventing placeholders — a
  Gradio/Starlette/Python-3.14 SSE compatibility issue (see Slice 2's entries above,
  reproduced in a from-scratch minimal Gradio app) interrupted live browser access
  partway through this session, and `WORKFLOW.md` is explicit that a manual/live
  check that wasn't actually performed must never be claimed as done — Slice 5
- 2026-07-27 — Footer icon anchors use `color: inherit` from their parent `<p class="twin-footer">` plus `fill: currentColor` on the SVG, at `#twin-app p.twin-footer a` specificity — Gradio's own `.prose` styling inside a `gr.HTML` block colours anchors and SVGs and beat a plainer `#twin-app .twin-footer a` rule; confirmed live before and after the change (icons now track the muted colour in both themes, at 6.22:1 light / 7.95:1 dark) — Phase 9
- 2026-07-27 — Fixed the Phase 6 stop-button regression by adding `stop_btn=True` to the custom `gr.Textbox` in `app.py` — `gr.ChatInterface` only applies its own `stop_btn=True` default when it constructs the textbox itself, and `gr.Textbox`'s own default is `False`, so supplying a custom textbox silently removed the control. Verified live by booting the real app with only `chat()` swapped for a one-word-per-second generator, which made the mid-stream state observable for the first time — Phase 9 follow-on
- 2026-07-27 — Added `ruff` as a dev dependency and, more importantly, an explicit `[tool.ruff]` config to `pyproject.toml` — `CLAUDE.md` had documented `uv run ruff check .` since Phase 7 but ruff was never installed, and with no config in the repo the rule set came from whatever ambient configuration the machine happened to have, so lint results were not reproducible across machines or CI — Phase 9 follow-on
- 2026-07-27 — Ruff per-file ignores are justified rather than blanket: `E402` for `app.py` and `tests/conftest.py` (both deliberately execute code before their imports and document why inline — the cold-start timestamp and the `load_dotenv` neutering), and `E501` for `context.py` and `styles.py` (the former's prompt lines must stay unwrapped because `tests/test_prompt.py` asserts on substrings that would otherwise break across lines; the latter is a CSS/JS string literal). `SIM117` is ignored project-wide because the `gr.Blocks`/`gr.Column` nesting mirrors the UI tree it builds — Phase 9 follow-on
- 2026-07-27 — Rewrote `FOOTER_HTML` from one long f-string into a `_footer_link()` helper over a `_FOOTER_LINKS` tuple to satisfy the 100-char line budget without wrapping HTML attributes mid-tag; the GitHub SVG path string was re-split at a different point in the process, so it was asserted byte-identical to the original afterwards rather than assumed — Phase 9 follow-on
- 2026-07-27 — Reversed Phase 8's third-person persona at the project owner's request: the twin now answers in Seyi's own first-person voice and must never reference its source documents. Phase 8's "third person" checkbox was downgraded to `[~]` with a pointer rather than left ticked, since silently leaving a contradicted decision marked done would misrepresent the history — Phase 10
- 2026-07-27 — Traced the document-referencing style to five compounding prompt instructions, the most surprising being Phase 9's own tool-firing examples: the prompt literally quoted `"the reference material doesn't specify"` and `"that isn't mentioned in his profile"` as *detection* cues for when to call `record_unknown_question`, and the model copied them as *style templates*. `tests/test_persona.py::test_prompt_no_longer_demonstrates_document_referencing_phrasings` guards against reintroducing them — Phase 10
- 2026-07-27 — Kept the "if a visitor asks directly whether you are an AI, say so" rule despite the persona change, and kept the UI disclosure — the owner asked for a first-person voice, not for the twin to deny being an AI. Persona and deception are different things; without this rule the twin would actively claim to be human when challenged — Phase 10
- 2026-07-27 — Updated `app.py`'s `UNANSWERED_PHRASES` alongside the prompt change: the Phase 9 backstop matched only document-referencing phrasings ("doesn't specify", "isn't mentioned"), so the new first-person voice ("I haven't worked directly with that") would have bypassed it and the owner would have silently stopped being notified about gaps. The old phrasings are retained as a regression net in case the persona ever slips — Phase 10
- 2026-07-27 — Live persona evals live in pytest under a `live` marker, deselected by default via `addopts = "-m 'not live'"`, and rebuild their own OpenAI client from `.env` via `dotenv_values` rather than relaxing `conftest.py`'s dummy-key guarantee — this satisfies the request for automated prompt-behaviour tests without making the default suite cost money, hit the network, or depend on model non-determinism (the concern Phase 7 raised when it deferred these) — Phase 10
- 2026-07-27 — The persona style detectors were narrowed after live evaluation produced two false positives on vocabulary the twin *should* use: "aligned to the source material" (a RAG term for a system under test) and "multi-million-record content migration" (a verified achievement in `summary.txt`). Document nouns now require a self-referential qualifier; "profile" alone stays bare as the most reliable tell — Phase 10
