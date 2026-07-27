---
name: phase
description: Start work on a numbered phase of docs/PLAN.md. Reads the phase, inspects the real code, and produces a plan for approval before editing anything.
argument-hint: "[phase number]"
---

# Start phase $1

You are beginning **Phase $1** of the improvement roadmap. Follow this sequence exactly.

## 1. Ground yourself in reality

Read, in this order:

1. `docs/PLAN.md` — locate Phase $1 and read its tasks and verification steps in full
2. `CLAUDE.md` — the hard rules apply to everything below
3. `docs/DECISIONS.md` if it exists
4. **Every source file Phase $1 touches** — actually open them. Do not plan against
   remembered or assumed code.

## 2. Report what you found

Before proposing anything, tell me in a few sentences what the current code actually
does in the area you are about to change, and call out anything that differs from what
`docs/PLAN.md` assumes. If the plan is wrong or a worse idea now that you have seen the
code, say so — I would rather change the plan than implement something I will regret.

## 3. Propose

Produce a plan covering:

- The specific edits, file by file
- Anything in the phase you are deliberately deferring, and why
- New dependencies (I must approve these separately — see `CLAUDE.md`)
- Any fact about Seyi's career you would need that I have not supplied. **Never fill
  these in yourself.** List them as questions.
- How you will verify, mapped to the phase's Verify section

Stop there. Do not edit files until I approve.

## 4. After approval

- Implement only what was approved, only for this phase
- Run the phase's verification steps and report results honestly, including failures
- Tick checkboxes in `docs/PLAN.md` only for work that genuinely passed verification
- Append one line per non-obvious decision to `docs/DECISIONS.md`
- Summarise what changed and what is still open — then **stop**. Do not roll into the
  next phase.