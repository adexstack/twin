---
name: evidence-check
description: Audit public profile, CV-routing copy, prompt, and README for career claims that are not traceable to approved evidence.
---

# Career evidence audit

Scan `summary.txt`, the system prompt in `context.py`, recruiter-facing copy, CV-routing
reasons/examples, tests/fixtures that assert career facts, and `README.md` for factual
claims about Seyi's career.

For **every** claim — role title, years of experience, team size, employer, industry,
tool, framework, certification, metric, or achievement — classify it:

- **Sourced** — traceable to `linkedin.pdf`, `summary.txt`, one of the two approved CVs,
  or something I stated in conversation. Cite where.
- **Unsourced** — cannot be traced. This is the dangerous category.
- **Marked** — already carries a `<!-- NEEDS EVIDENCE -->` comment.

Report unsourced claims with file and line and ask the specific question that would
resolve each. In a YOLO implementation run, mark public copy with
`<!-- NEEDS EVIDENCE: ... -->` or omit the unsupported claim, then continue with
unaffected work. In a standalone audit, report only.

Also flag:

- Vague filler that survived Phase 1 ("passionate", "results-driven", "proven track record")
- Any claim that implies a credential or qualification not evidenced anywhere
- Anything in the public-facing profile that reads as private (exact salary figures,
  personal address, anything I would not want a stranger to read)
- Any routing explanation that claims CV/job fit beyond the approved evidence
- Any job-description text that has been copied into logs, analytics, prompts beyond the
  current request, documentation, or fixtures

This project's worst failure mode is a confident, plausible, false statement about a real
person's career. Be suspicious of anything that sounds impressive but cannot be traced.
