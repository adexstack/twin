---
name: verify-phase
description: Independently verify a completed phase of docs/PLAN.md against its acceptance criteria. Adversarial review - looks for what was missed, faked, or broken.
argument-hint: "[phase number]"
---

# Verify phase $1

Act as a reviewer who did **not** write this code and assumes it is subtly wrong.
Your job is to find problems, not to confirm success. A verification that finds nothing
is only credible if you actually tried.

## Check

1. Read Phase $1 in `docs/PLAN.md`. For **each** task and each Verify item, determine
   whether it is genuinely done. Read the code — do not trust checkbox state or commit
   messages.
2. Run the tests and the linter. Report real output.
3. Re-read the hard rules in `CLAUDE.md` and check each one against the diff:
   - Any career fact present that was not supplied by me?
   - Any pip usage, or a `requirements.txt` that has crept back in?
   - Any dependency added without a version constraint?
   - Can a Pushover failure break a chat response?
   - Are emails logged unmasked anywhere?
   - Do data files resolve relative to the module?
   - Can any latency/status string reach the model's message list?
4. If Phase 3 or later: specifically probe the streaming path —
   - Are tool calls accumulated by `index`, or does the code assume one call per chunk?
   - Is the round cap actually enforced, or just declared?
   - Is the stream closed on the error path as well as the happy path?
   - Is the completed assistant message preserved into the next turn?
5. Look for checkboxes ticked in `docs/PLAN.md` that the code does not support.

## Report

Give me:

- **Confirmed** — items you verified as genuinely done, with the evidence
- **Not done / partial** — with file and line
- **Falsely ticked** — checkboxes claiming more than the code delivers
- **New risks** — problems introduced that were not in the plan

Do not fix anything. Report only. Untick any checkbox that does not hold up, and say
which ones you unticked and why.