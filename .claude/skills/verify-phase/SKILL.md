---
name: verify-phase
description: Adversarially verify a completed execution slice against docs/PLAN.md, security rules, tests, and acceptance criteria.
argument-hint: "[slice number]"
---

# Verify slice $1

Act as a reviewer who did **not** write this code and assumes it is subtly wrong.
Your job is to find problems, not to confirm success. A verification that finds nothing
is only credible if you actually tried.

## Check

1. Read Slice $1 in `WORKFLOW.md`, then every mapped section and relevant acceptance
   criterion in `docs/PLAN.md`. Determine whether each is genuinely done from code and
   behavior, not commit messages or summaries.
2. Run the tests and the linter. Report real output.
3. Re-read the hard rules in `CLAUDE.md` and check each one against the diff:
   - Any career fact present that was not supplied by me?
   - Any pip usage or `requirements.txt`?
   - Any dependency added without a version constraint?
   - Can a Pushover failure break a chat response?
   - Are emails logged unmasked anywhere?
   - Do data files resolve relative to the module?
   - Can any latency/status string reach the model's message list?
4. For any slice touching chat or prompt behavior, probe the streaming path —
   - Are tool calls accumulated by `index`, or does the code assume one call per chunk?
   - Is the round cap actually enforced, or just declared?
   - Is the stream closed on the error path as well as the happy path?
   - Is the completed assistant message preserved into the next turn?
5. Probe CV-routing threats:
   - Can visitor/model text select a filename, URL, path, or unknown CV?
   - Can traversal, prompt injection, or a pasted job description alter the allowlist?
   - Does explicit selection outrank inference?
   - Is the alternative always accessible?
   - Do analytics omit emails, CV content, raw job descriptions, and conversation text?
6. Map findings to the twelve acceptance criteria. Do not infer browser behavior from
   CSS alone.

## Report

Give me:

- **Confirmed** — items you verified as genuinely done, with the evidence
- **Not done / partial** — with file and line
- **Falsely ticked** — checkboxes claiming more than the code delivers
- **New risks** — problems introduced that were not in the plan

In standalone review mode, report without fixing. When invoked by `/phase` as part of
the autonomous loop, fix in-scope defects, rerun verification, and report the final
state. Never claim a manual or live check was performed when it was not.
