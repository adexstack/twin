---
name: evidence-check
description: Audit summary.txt, the system prompt, and README for any career claim that was not supplied by the user. Guards against fabricated experience, metrics, or credentials.
---

# Career evidence audit

Scan `summary.txt`, the system prompt in `context.py`, and `README.md` for factual
claims about Seyi's career.

For **every** claim — role title, years of experience, team size, employer, industry,
tool, framework, certification, metric, or achievement — classify it:

- **Sourced** — traceable to `linkedin.pdf`, to the original `summary.txt`, or to
  something I stated in conversation. Cite where.
- **Unsourced** — cannot be traced. This is the dangerous category.
- **Marked** — already carries a `<!-- NEEDS EVIDENCE -->` comment.

Report the unsourced claims as a numbered list, quoting each one verbatim with its file
and line, and asking me the specific question that would resolve it. Do not remove or
rewrite anything.

Also flag:

- Vague filler that survived Phase 1 ("passionate", "results-driven", "proven track record")
- Any claim that implies a credential or qualification not evidenced anywhere
- Anything in the public-facing profile that reads as private (exact salary figures,
  personal address, anything I would not want a stranger to read)

This project's worst failure mode is a confident, plausible, false statement about a real
person's career. Be suspicious of anything that sounds impressive but cannot be traced.