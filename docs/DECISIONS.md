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