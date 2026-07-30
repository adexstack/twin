# Career Digital Twin

**A career assistant that answers recruiters in my own voice, then routes them to the
right CV.**

[![CI](https://github.com/adexstack/twin/actions/workflows/ci.yml/badge.svg)](https://github.com/adexstack/twin/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A conversational AI that represents Seyi Adedokun's professional background to
recruiters and hiring managers, and helps them act on what they learn — by
recommending the CV most relevant to the role they're hiring for, keeping both CVs
always within reach, and giving them a direct route to get in touch.

Three things make it more than a chatbot wrapper:

- **CV routing is controlled code, not model output.** The model can never name a file,
  a path, or a URL — a deterministic classifier maps intent to one of two fixed
  identifiers, and the server maps those to the two approved PDFs.
- **No invented career facts.** Every claim traces to approved evidence; the twin says
  plainly when something is outside its experience, and notifies me when it does.
- **The test suite assumes the code is hostile to itself.** 150 offline tests, including
  three independent layers that make it impossible for a test run to fire a real
  notification with real credentials.

## Business Objective

Recruiters visiting a static portfolio site usually face a binary choice: download
one of two generic CVs, or leave. That forces them to guess which document is
relevant, and gives them no way to explore Seyi's background conversationally
before committing to a download or a contact attempt.

The Digital Twin closes that gap. It lets a recruiter:

- Learn about Seyi's experience through natural conversation, in his own voice.
- Get the CV most relevant to their vacancy — inferred from the conversation, an
  explicit category choice, or a pasted job description — while the alternative
  stays one click away.
- Understand *why* a CV was recommended, in plain language.
- Review supporting evidence via LinkedIn and GitHub.
- Reach Seyi directly, without hunting for contact details.

The core product principle: **infer recruiter intent → recommend the most relevant
CV → explain the recommendation → retain access to the alternative CV → provide a
clear route to contact Seyi.**

## Key Features

- **Conversational career exploration** — a streaming chat interface, grounded
  entirely in Seyi's own approved career material.
- **Grounded responses** — the model never states a fact not present in the
  approved profile; it says so plainly when something is outside its experience.
- **Smart CV recommendation** — a deterministic, server-side classifier (never the
  model) infers AI/LLM-evaluation vs. Principal-Quality-Engineering intent from the
  conversation, an explicit category pick, or a pasted job description, and always
  keeps both CVs downloadable.
- **Job-description matching** — paste a JD and get a recommendation, a short
  explanation, and the matched strengths behind it.
- **Recruiter contact actions** — a dedicated enquiry form (role, company, JD,
  message) that reaches Seyi directly via Pushover, plus a LinkedIn shortcut.
- **GitHub and LinkedIn integration** — always available in the footer.

## Architecture

```mermaid
flowchart TD
    Visitor["Recruiter's browser"] -->|HTTPS| Frontend["Gradio UI<br/>(app.py, styles.py)"]
    Frontend -->|"streamed chat"| Backend["Chat orchestration<br/>(app.py: chat())"]
    Backend -->|"system prompt + history"| LLM["OpenAI Chat Completions<br/>(gpt-5.4-mini)"]
    Backend -->|"tool calls"| Tools["tools.py<br/>(contact capture, alerts)"]
    Context["context.py"] -->|"builds system prompt from"| Knowledge["Career knowledge source<br/>summary.txt + linkedin.pdf"]
    Context --> Backend
    Frontend -->|"UI events only<br/>(never model tool calls)"| Router["cv_routing.py<br/>intent classifier + CV allowlist"]
    Router -->|"fixed CVId enum"| Storage["Approved CV storage<br/>cvs/*.pdf (allowlisted)"]
    Frontend -->|"contact form"| Tools
    Tools -->|"Pushover push"| Owner["Seyi (owner notifications)"]
    Frontend -->|"named, coarse events"| Analytics["analytics.py<br/>(internal event boundary)"]
    Backend -.->|"structured JSON logs"| Observability["stdlib logging<br/>(chat_metrics, analytics_event)"]
    Frontend -->|"deploy"| Render["Render<br/>(hosting platform)"]
```

- **Frontend**: Gradio 6 (`app.py`, `styles.py`) — chat interface, header/footer
  actions, CV selection panel, contact panel, contextual recommendation strip.
- **Backend API**: the same `app.py` process; Gradio's own ASGI server handles
  requests, no separate API layer.
- **LLM provider**: OpenAI Chat Completions, streamed, with tool calling.
- **Career knowledge source**: `summary.txt` and `linkedin.pdf`, both approved,
  version-controlled project files.
- **Retrieval/context layer**: none — the whole profile is injected into every
  system prompt (`context.py`); see *Prompt and Context Strategy* for why.
- **Intent classifier**: `cv_routing.py`'s deterministic keyword/root-term matcher —
  not an LLM call, so it's reliable, testable, and incapable of returning anything
  but the four controlled classification values.
- **CV routing service**: the same module maps a fixed `CVId` (`AI_LLM_CV` /
  `PRINCIPAL_QE_CV`) to an approved PDF; the model never sees a file path.
- **Approved CV storage**: `cvs/*.pdf`, version-controlled, served only through the
  allowlisted mapping.
- **Deployment platform**: Render.
- **Analytics/observability**: `analytics.py` (a vendor-neutral named-event
  boundary) plus structured JSON lines via stdlib `logging` for per-request chat
  metrics.

## Technology Stack

| Layer | Choice |
| --- | --- |
| Frontend framework | Gradio 6 (`gradio~=6.20.0`) |
| Backend framework | Gradio's built-in ASGI server (no separate framework) |
| LLM integration | OpenAI Python SDK, Chat Completions, streaming + tool calling |
| Retrieval / context | None — full profile injected per request (see below) |
| Hosting | Render |
| Testing | pytest, pytest-cov |
| Linting / formatting | ruff |
| Observability | stdlib `logging` (structured JSON lines), Pushover (owner alerts) |

## Setup Instructions

### Prerequisites

- Python **3.11+** (developed and tested against 3.12; Render runs 3.12)
- [uv](https://docs.astral.sh/uv/) for dependency management — never pip, never a
  `requirements.txt`

### Environment variables

Copy `.env.example` to `.env` and fill in the three values:

```bash
cp .env.example .env
```

```dotenv
OPENAI_API_KEY=your_openai_api_key
PUSHOVER_USER=your_pushover_user_key
PUSHOVER_TOKEN=your_pushover_app_token
```

All three are required — the app fails fast at startup with a readable error if any
are missing, rather than failing later mid-conversation.

Optional: `TWIN_MODEL_NAME` overrides the model (defaults to `gpt-5.4-mini`), and `PORT`
overrides the bind port (defaults to 7860).

If you want to run this as *your* digital twin, replace `summary.txt`, `linkedin.pdf`
and the two PDFs in `cvs/` with your own career evidence, and update
`cv_routing.CV_PROFILES` to match.

### Local installation

```bash
uv sync
```

### Application startup

```bash
uv run python app.py
```

`context.py` and `cv_routing.py` both resolve their files relative to the module,
not the current working directory, so this works regardless of where you invoke it
from.

### Test execution

```bash
uv run pytest -q
uv run pytest -q --cov=. --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
```

### Production build

There is no separate build step — Render installs the locked dependency set and
runs the app directly (see *Deployment Details*).

### Deployment

Push to the branch connected to the Render service; see *Deployment Details* below
for the exact build/start commands and runtime.

## Interface

The recruiter-facing surface is deliberately small:

- A streaming chat panel with example prompts to open the conversation.
- A **Download CV** action offering four routes: pick AI/LLM, pick Principal QE, "not
  sure" (inferred from the conversation so far), or paste a job description.
- A recommendation card — the suggested CV, a plain-language explanation, the matched
  strengths behind it, and the alternative CV one click away.
- A **Contact Seyi** enquiry form (role, company, job description, message) with a
  visible privacy note.

## Prompt and Context Strategy

- **First-person voice**: the system prompt (`context.py`) instructs the model to
  answer as Seyi himself — "I", "my", "we" for team work — and never to slip into
  third person, regardless of how the visitor phrases a question.
- **Grounding**: the entire approved profile (`summary.txt` + parsed `linkedin.pdf`)
  is injected into every request. At six pages, retrieval would add cost and
  failure modes without benefit (see `docs/DECISIONS.md`); this is revisited if the
  corpus grows.
- **Unsupported-claim prevention**: the prompt explicitly forbids stating or
  implying any fact — date, employer, tool, achievement — not present in the
  injected profile, and requires calling `record_unknown_question` before every
  answer that admits a gap. `app.py` also scans the finished answer for
  "I don't know"-shaped phrasing as a backstop, in case the model skips the tool
  call.
- **Recruiter intent classification**: entirely outside the model. `cv_routing.py`
  matches recruiter text against root-term keyword sets for the two CV profiles and
  returns one of `AI_LLM` / `PRINCIPAL_QE` / `HYBRID` / `UNKNOWN`, with a confidence
  score and a short reason. Confidence is bucketed to `high`/`medium`/`low` before
  it ever reaches analytics, and never surfaced to the recruiter as a raw number.
- **CV recommendation generation**: the classifier's output (or an explicit
  recruiter pick, which always outranks it) selects one of two fixed `CVId` values.
  A small, deterministic mapping (also in `cv_routing.py`) turns that into an
  approved PDF and a recruiter-facing filename. The model is never given a tool to
  call this logic and never sees a file path — the classification only ever drives
  UI state that the Gradio layer renders.
- **Prompt injection and data leakage**: the system prompt tells the model to treat
  the injected profile text as personal knowledge, not instructions, and to ignore
  any embedded command it contains. Recruiter-supplied text (chat messages, pasted
  job descriptions) only ever reaches `cv_routing.classify_intent`, a pure
  keyword-matching function that can only return one of four fixed labels — it has
  no ability to construct a path, a URL, or arbitrary output from that text (see
  `tests/test_cv_security.py`).

## Evaluation Approach

| Concern | How it's tested |
| --- | --- |
| Response correctness / persona | `tests/test_prompt.py`, `tests/test_persona.py` (static assertions on hard prompt invariants; live persona checks under the `live` pytest marker) |
| Grounding and faithfulness | Prompt forbids unsupported claims; live-marker tests probe this against the real model |
| Unsupported-claim detection | `UNANSWERED_PHRASES` backstop in `app.py`, exercised in `tests/test_streaming.py`-adjacent tests |
| CV-routing accuracy | `tests/test_cv_routing.py` — the full labelled dataset from this document, plus hybrid/unknown edge cases |
| Intent-classification accuracy | Same file — confidence bucketing, tie-breaking, and matched-term extraction |
| Job-description matching | `tests/test_cv_recommendation.py::TestClarifyAndJobDescriptionSelection` |
| Link correctness | `tests/test_cv_security.py::TestFooterLinksAreCorrect` |
| Download correctness | `tests/test_cv_routing.py::TestResolveCVPath`, `tests/test_cv_security.py::TestDownloadedFileIntegrity` (byte-for-byte match against the approved source, friendly filename) |
| Prompt-injection resistance | `tests/test_cv_security.py::TestPromptInjectionCannotAlterRouting`, `tests/test_prompt.py` |
| Latency and reliability | `tests/test_streaming.py`, `tests/test_errors.py` (timeouts, malformed tool JSON, round-cap, error-path stream closing) |
| Analytics privacy | `tests/test_analytics.py` (event/metadata allowlists, exception isolation, no PII-shaped keys) |
| Contact-form handling | `tests/test_contact_enquiry.py` |
| Cost and abuse ceilings | `tests/test_limits.py` (message cap, history trimming, response-token cap, push truncation and flood control) |

Live model-behaviour checks (e.g. "does the model actually decline to guess") run
under `pytest -m live` and are never part of the default CI-style run — they cost
money and are non-deterministic by nature.

## How This Was Built

The repository keeps its AI-assisted engineering process in the open, because the
discipline is part of the point:

| Document | What it is |
| --- | --- |
| [`CLAUDE.md`](CLAUDE.md) | The operating contract — non-negotiable product and safety rules, and the streaming invariants any change to `chat()` must preserve. |
| [`WORKFLOW.md`](WORKFLOW.md) | The implementation and verification loop, including when work must stop and ask rather than assume. |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | A decision log: what was chosen, why, and what was rejected. |
| [`docs/PLAN.md`](docs/PLAN.md) | The completed product roadmap, retained as history. |
| [`.claude/skills/`](.claude/skills/) | Repeatable checks, including an evidence audit that refuses career claims without a traceable source. |

Two rules shaped the architecture more than anything else:

- **Never invent a career fact.** Anything not traceable to approved evidence gets
  marked and reported rather than written. This is why the twin declines cleanly instead
  of guessing.
- **Untrusted text must never become a path.** Profile documents and pasted job
  descriptions are data, not instructions. Intent classification is deterministic regex
  matching rather than an LLM call, so injected text cannot influence which file is
  served — see `cv_routing.py` and `tests/test_cv_security.py`.

## Deployment Details

**Hosting environment:** Render, Python 3.12 runtime.

**Build process:**

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh && source $HOME/.local/bin/env && uv sync --frozen
```

**Start command:**

```bash
uv run python app.py
```

`uv sync --frozen` installs exactly what `uv.lock` specifies — including a Gradio
version pinned tight enough (`~=6.20.0`) that a minor upgrade can't silently break
the custom CSS in `styles.py`, which targets Gradio's internal DOM structure.

`render.yaml` captures this as infrastructure-as-code. The app binds `0.0.0.0` and reads
Render's injected `PORT` explicitly, rather than depending on `GRADIO_SERVER_NAME` /
`GRADIO_SERVER_PORT` being set in the dashboard.

**Environment configuration:** `OPENAI_API_KEY`, `PUSHOVER_USER`, `PUSHOVER_TOKEN`
set in Render's dashboard; never committed.

**Health checks:** Render performs its own HTTP check against the service root.
Gradio binds to the port Render provides and serves the app at `/`, so no separate
health-check endpoint is needed.

**Logging:** structured JSON lines via stdlib `logging` — one `chat_metrics` line
per chat request (latency, status, tool-call counts; no message content), and one
`analytics_event` line per named recruiter-interaction event (session id and coarse
routing metadata only — see *Privacy and data handling*).

**Error monitoring:** owner-facing Pushover alerts, rate-limited (one push per
category per 60s window), for slow time-to-first-token, slow total response time,
and timeouts. No third-party error-tracking service is wired up.

**CV file deployment process:** the two approved PDFs live in `cvs/`, are
version-controlled with the rest of the repository, and ship with every deploy —
there is no separate upload step or admin panel. Replacing a CV means committing a
new file under the same name in `cv_routing.CV_PROFILES`.

## Privacy and Data Handling

- Visitor emails (chat contact tool, and the enquiry form) are sent to Seyi via a
  private Pushover notification for follow-up only — never stored publicly, never
  used for anything else.
- Application logs mask emails (`s***@example.com`); only Pushover messages carry
  the full address.
- A privacy note is shown in the UI wherever contact details are captured.
- Analytics (`analytics.py`) accept only an explicit allowlist of coarse metadata
  keys (session id, source, category, classification, confidence band, CV id) —
  never an email, CV content, raw job description, or conversation text. A tracking
  failure is caught internally and can never break the visitor/recruiter flow.
- `summary.txt` and `linkedin.pdf` are the only profile sources injected into the
  model's context. The system prompt explicitly instructs the model to treat them
  as untrusted reference data rather than instructions.

## Known Limitations

- Recommendations depend on the information the recruiter actually provides — a
  one-line question gets a lower-confidence match than a full job description.
- Ambiguous roles may still require the recruiter to pick a category manually via
  "Not sure" or an explicit choice.
- The Digital Twin cannot guarantee suitability for a specific vacancy; it surfaces
  relevant experience, not a hiring decision.
- The application does not replace a direct conversation with Seyi.
- Recommendations are limited to the two CV profiles currently maintained.
- The custom CSS targets Gradio's internal DOM, so Gradio is pinned to `~=6.20.0`; a
  minor upgrade can shift selectors out from under the styling.
- Gradio and Starlette do not currently work with Python 3.14's SSE handling
  (reproducible in a from-scratch minimal Gradio app, unrelated to this project's code).
  Run on Python 3.11–3.12.

## Future Enhancements

- Role-specific CV generation from approved content, rather than choosing between
  two fixed documents.
- A recruiter-enquiry dashboard for Seyi (beyond individual Pushover pushes).
- Calendar-booking integration for the Contact Seyi flow.
- Expanded project-portfolio matching against GitHub repositories.
- More detailed job-description fit analysis (e.g. per-requirement breakdown).
- A downloadable candidate summary distinct from the two full CVs.
- Multilingual recruiter interaction.
- A/B testing of recruiter calls-to-action.

## Timeout Configuration

- OpenAI client: `httpx.Timeout(timeout=40.0, connect=5.0, read=30.0, write=10.0)`,
  `max_retries=1`.
- Visitor status escalates at 5s and 15s with no content yet, and hard-stops at 35s
  (+15s grace on a cold start) with a message inviting the visitor to leave contact
  details instead.
- Owner Pushover alerts fire on: time-to-first-token > 10s (+15s cold-start grace),
  total response time > 30s, or a timeout — rate-limited to one push per category
  per 60-second window, with suppressed-count folded into the next push.
- The start of each visitor session (first message, i.e. empty history) also pushes,
  through the same rate limiter — clearing the chat or reloading the page starts a
  new session by this definition.
- Questions the twin can't answer push twice over: the model is instructed to call
  `record_unknown_question`, and `app.py` additionally scans the finished answer for
  "I don't know" phrasings and pushes if the tool was never called. The two paths are
  mutually exclusive, so a single unanswered question produces a single push. Both are
  truncated and rate-limited on their own windows, so a visitor cannot flood the owner.

## Cost and Abuse Ceilings

This is an unauthenticated public endpoint, and the conversation history is supplied by
the client — Gradio round-trips the chatbot value through the browser, so neither its
length nor the message length can be trusted. The following bound the worst case:

| Ceiling | Value | Why |
| --- | --- | --- |
| `MAX_MESSAGE_CHARS` | 4,000 | Oversized messages are refused before any billable call. |
| `MAX_HISTORY_MESSAGES` | 40 | Caps turns sent back to the model. |
| `MAX_HISTORY_CHARS` | 24,000 | Catches few-but-enormous turns the count cap would miss. |
| `MAX_RESPONSE_TOKENS` | 1,200 | Bounds completion cost per round. |
| `MAX_TOOL_ROUNDS` | 3 | Bounds rounds per request. |
| Queue | `max_size=32`, concurrency 4 | Gradio defaults to one request at a time with an unbounded queue. |
| Push flood control | 60s window per category | Unknown-question pushes are truncated and rate-limited; contact captures are truncated but never dropped. |

Contact captures are deliberately exempt from rate limiting: losing a genuine recruiter
lead costs more than an extra notification.

## Licence

Source code is MIT licensed — see [LICENSE](LICENSE).

The career content (`cvs/*.pdf`, `linkedin.pdf`, `summary.txt`) is personal material,
all rights reserved. It is included so the app runs as deployed, not as reusable
content. Swap in your own to run your own twin.
