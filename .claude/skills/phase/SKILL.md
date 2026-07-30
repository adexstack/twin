---
name: phase
description: Implement or resume a numbered execution slice from WORKFLOW.md autonomously, with verification before continuing.
argument-hint: "[slice number]"
---

# Implement slice $1

You are beginning or resuming **Slice $1** of the active roadmap in YOLO maintenance
mode. `WORKFLOW.md` maps slices to requirements in `docs/PLAN.md`.

## 1. Ground yourself in reality

Read, in this order:

1. `WORKFLOW.md` — locate Slice $1 and its plan-section mapping
2. `docs/PLAN.md` — read every mapped requirement and relevant acceptance criterion
3. `CLAUDE.md` — its product, privacy, evidence, and safety rules apply
4. The current-decision section of `docs/DECISIONS.md`
5. **Every source and test file Slice $1 touches** — actually open them. Do not plan against
   remembered or assumed code.
6. `git status` and the diff for pre-existing changes — preserve user work.

## 2. Report what you found

Briefly state what the current code actually
does in the area you are about to change, and call out anything that differs from what
`docs/PLAN.md` assumes. If the plan is wrong or a worse idea now that you have seen the
code, say so.

## 3. Propose

Maintain a concise working plan covering:

- The specific edits, file by file
- Anything in the slice you must defer, and why
- Any justified new dependency
- Any fact about Seyi's career you would need that I have not supplied. **Never fill
  these in yourself.** List them as questions.
- How you will verify it against the plan's tests and acceptance criteria

Do not stop for approval. Implement immediately unless a pause condition in
`CLAUDE.md` applies.

## 4. Implement and verify

- Implement the full slice with the smallest cohesive changes
- Run targeted checks while working, then the slice's complete offline verification
- Diagnose and fix failures; never weaken a test merely to make it pass
- Append one line per non-obvious decision to `docs/DECISIONS.md`
- Run an adversarial review using the standards in `/verify-phase`
- Continue to the next slice automatically if this one is verified and no pause
  condition applies

`docs/PLAN.md`'s original slices are all delivered, so this skill now applies to whatever
slice the owner names for follow-on work, not to a remaining backlog.
