# Security policy

## Reporting a vulnerability

Please report security issues privately rather than opening a public issue.

Use [GitHub's private vulnerability reporting](https://github.com/adexstack/twin/security/advisories/new)
on this repository, or reach out via the LinkedIn link in the application footer.

Please include enough detail to reproduce the issue. I aim to acknowledge reports
within a few days.

## Scope

This is a personal career assistant. The parts most worth scrutiny:

- **CV download routing** (`cv_routing.py`) — only two fixed, server-owned `CVId`
  values may ever reach `resolve_cv_path`. Model output and visitor text never
  become a path, filename, or URL. Traversal attempts are regression-tested in
  `tests/test_cv_security.py`.
- **Prompt injection** — profile documents and pasted job descriptions are treated
  as untrusted data. Injected instructions must not change system behaviour, CV
  mappings, file paths, or tool use. Intent classification is deterministic regex
  matching, not an LLM call, so injected text cannot influence file selection.
- **Visitor privacy** — full visitor emails, raw conversations, pasted job
  descriptions, and CV contents are never logged. Application logs mask emails;
  analytics accept only an allowlist of coarse metadata keys.

## Out of scope

- Findings that require access to the owner's OpenAI, Pushover, or Render accounts.
- Rate-limit and volumetric denial-of-service reports against the hosted instance.
  Please don't load-test the live deployment.
- The career content itself (CVs, LinkedIn export, profile summary) — these are
  published deliberately.
