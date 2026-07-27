# Decision log

One line per non-obvious choice. Newest at the bottom. Format:

`YYYY-MM-DD — Decision — Why — Phase`

---

# Technical decisions

| Decision | Rationale |
| --- | --- |
| Use uv with `pyproject.toml` and `uv.lock` | Provides reproducible dependency management. |
| Use Gradio for the web interface | Keeps the UI compact and Python-native. |
| Keep career sources in text and PDF files | Separates profile evidence from application logic. |
| Keep integrations in `tools.py` | Isolates external side effects from chat orchestration. |
Add dated entries when a change introduces a durable architectural trade-off.

| Keep Chat Completions rather than migrating to the Responses API — Keeps the streaming rewrite focused; migration is a separate, later decision — Phase 3
| Inject the full profile into every request instead of adding retrieval — Six-page source is small enough that RAG adds cost and failure modes without benefit; revisit if the corpus grows — Phase 1
| Pin all dependencies exactly — `styles.py` targets Gradio internal selectors, so a minor upgrade can silently break the UI — Phase 7
| 2026-07-27 — Used `linkedin.pdf` as the primary evidence source for the `summary.txt` rewrite rather than asking for all facts fresh — it already contained 16+ years of employer history, metrics, and toolkit as an existing project file; only team-transformation/hiring scope and any escape-rate metrics remain as `NEEDS EVIDENCE` markers — Phase 1
| 2026-07-27 — Resolved a location conflict (summary.txt: London vs linkedin.pdf header: Gravesend) and an employment-status conflict (K2 Integrity's stated end date of May 2026 had already passed) by asking the user directly rather than picking a source — Phase 1
| 2026-07-27 — Declared `httpx` as a direct dependency (`uv add httpx`, `>=0.28.1,<1`) rather than relying on it transitively via openai/gradio — the OpenAI client's explicit `httpx.Timeout` config imports it directly, so an undeclared transitive dependency would be fragile — Phase 2
| 2026-07-27 — Introduced stdlib `logging` (module-level `basicConfig`) in place of `print()`, ahead of Phase 4's structured logging — needed a foundation to log internally without exposing stack traces or PII to visitors — Phase 2
| 2026-07-27 — On Pushover failure, `record_user_details`/`record_unknown_question` return `{"recorded": False, "reason": ...}` instead of the prior hardcoded `"OK"` — the chat turn must still complete, but the tool result should not lie about whether the owner was actually notified — Phase 2
| 2026-07-27 — `tools.handle_tool_calls` now accepts plain dicts in the OpenAI wire shape (`{"id", "type", "function": {"name", "arguments"}}`) instead of SDK `ChatCompletionMessageToolCall` objects — this is what the streaming accumulator in `app.py` reconstructs from chunk deltas, and it's also the exact shape the API expects back in `messages` on the next round, so one representation serves both — Phase 3
| 2026-07-27 — Malformed tool-call argument JSON is caught inside `handle_tool_calls` (not in `chat()`) and turned into a `{"recorded": False, "reason": "malformed arguments"}` tool result instead of raising — keeps the existing round loop as the single recovery path, so the model can respond gracefully without a special-cased branch in the streaming code — Phase 3
| 2026-07-27 — Deferred a checked-in `pytest` suite to Phase 7 per user decision; Phase 3's chunk-accumulation, malformed-JSON, multi-tool-call, and round-cap behavior were verified with a non-committed scratch script instead — avoids adding a dependency mid-phase against CLAUDE.md's "ask first" rule while still substantively verifying the logic — Phase 3