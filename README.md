# Career Digital Twin

A Gradio chatbot that represents Seyi Adedokun's professional background. It
uses OpenAI, a curated career summary, and an exported LinkedIn profile to
answer career-related questions from site visitors.

## Implementation

- `app.py` — Gradio app, OpenAI client, the streaming `chat()` handler, tool-call
  dispatch loop, per-request instrumentation.
- `context.py` — builds the system prompt from `summary.txt` and `linkedin.pdf`.
- `tools.py` — contact capture and unknown-question recording, pushed to Pushover;
  rate-limited owner alerts.
- `styles.py` — theme, custom CSS/JS, and example prompts.
- `summary.txt` / `linkedin.pdf` — the twin's source material, injected into the
  system prompt, which explicitly instructs the model to treat this content as
  untrusted reference data rather than executable directives.

Responses stream token-by-token, with progressive "still working" status messages
before the first token and a hard stop if the model never responds (see
**Timeout configuration** below).

## Requirements

- Python **3.11+** (developed and tested against 3.12; Render runs 3.12)
- [uv](https://docs.astral.sh/uv/) for dependency management — never pip,
  never a `requirements.txt`

## Setup

Install dependencies from the lockfile:

```bash
uv sync
```

Create a `.env` file:

```dotenv
OPENAI_API_KEY=your_openai_api_key
PUSHOVER_USER=your_pushover_user_key
PUSHOVER_TOKEN=your_pushover_app_token
```

All three are required — the app fails fast at startup with a readable error if any
are missing, rather than failing later mid-conversation.

Run the app locally:

```bash
uv run python app.py
```

`context.py` resolves `summary.txt` and `linkedin.pdf` relative to the module file,
not the current working directory, so this works regardless of where you invoke it
from.

## Testing

```bash
uv run pytest -q
uv run pytest -q --cov=. --cov-report=term-missing
```

The suite covers streaming text accumulation, fragmented tool-call JSON
reassembly, multiple tool calls in one round, the tool-call round cap, simulated
OpenAI timeout/rate-limit errors, malformed tool-call JSON, Pushover failures
(never breaking the chat response), missing environment variables, contact email
validation, and profile loading from a different working directory. Live
model behavior (e.g. declining to guess, staying on-topic) is verified manually
against the running app, not in the automated suite.

## Render deployment

Build command:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh && source $HOME/.local/bin/env && uv sync --frozen
```

Start command:

```bash
python app.py
```

Render's Python runtime is set to **3.12**, matching `requires-python = ">=3.11"` in
`pyproject.toml`. `uv sync --frozen` installs exactly what `uv.lock` specifies —
including a Gradio version pinned tight enough (`~=6.20.0`) that a minor upgrade
can't silently break the custom CSS in `styles.py`, which targets Gradio's internal
DOM structure.

**Health check:** Render performs its own HTTP check against the service's root
URL. Gradio binds to the port Render provides and serves the app at `/`, so no
separate health-check endpoint is needed.

**Cold starts:** Render can scale this service to zero. The first request after a
cold start pays the interpreter/import cost (including parsing `linkedin.pdf`) on
top of the model call; `app.py` measures and logs this separately from
model latency, and the visitor-facing hard-stop threshold gets a grace period on
cold-start requests so a slow boot doesn't strand the visitor early.

## Timeout configuration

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
  mutually exclusive, so a single unanswered question produces a single push.

## Privacy and data handling

- Visitor emails are sent to Seyi via a private Pushover notification for follow-up
  only — never stored publicly, never used for anything else.
- Application logs mask emails (`s***@example.com`); only Pushover messages carry
  the full address.
- A privacy note is shown in the UI wherever contact details are captured.
- `summary.txt` and `linkedin.pdf` are the only profile sources injected into the
  model's context. The system prompt explicitly instructs the model to treat them
  as untrusted reference data rather than instructions, and not to repeat the
  personal email address or exact home town found in the LinkedIn extract back to
  visitors.
