# Working the plan with Claude Code

A workflow for taking the digital twin from proof of concept to production, without
losing your grip on a codebase you wrote yourself.

---

## Install the scaffold

From this folder, copy into `~/seyi/AI-LLM/ed-donner/twin/`:

```
CLAUDE.md              →  twin/CLAUDE.md
docs/PLAN.md           →  twin/docs/PLAN.md
docs/DECISIONS.md      →  twin/docs/DECISIONS.md
dot-claude/            →  twin/.claude/          # rename dot-claude to .claude
```

So the result is:

```
twin/
├── CLAUDE.md
├── app.py
├── context.py
├── tools.py
├── styles.py
├── summary.txt
├── linkedin.pdf
├── pyproject.toml
├── uv.lock
├── docs/
│   ├── PLAN.md
│   └── DECISIONS.md
└── .claude/
    ├── settings.json
    └── skills/
        ├── phase/SKILL.md
        ├── verify-phase/SKILL.md
        └── evidence-check/SKILL.md
```

The three `SKILL.md` files are **not** interchangeable copies — each sits in its own
named directory, and that directory name is what you type as the command. See
[How skills work](#how-skills-work) below.

Then, before anything else:

```bash
cd ~/seyi/AI-LLM/ed-donner/twin
git init && git add -A && git commit -m "baseline before AI-assisted work"
```

That commit is your undo button. Everything from here is diffable against code you wrote
entirely yourself.

Check the **Commands** section of `CLAUDE.md` against how you actually run things. It
assumes uv (`uv sync`, `uv run pytest`) per your decision log. Claude will use whatever
is written there verbatim, so a wrong command costs a round trip every session.

---

## The five files and why each exists

**`CLAUDE.md`** is loaded automatically at the start of every session in this directory.
It is not documentation for humans — it is a standing instruction set. Everything in it
is paid for in context on every single turn, which is why it stays short and consists
almost entirely of rules rather than description. The hard-rules section is the important
part: it encodes the failure modes specific to *this* project (fabricated career facts,
Pushover breaking chat, unpinned Gradio breaking CSS) so you do not have to restate them
in every prompt.

**`docs/PLAN.md`** is the roadmap, phased and ordered. It exists as a file rather than a
conversation so it survives session boundaries, context compaction, and you going away
for a week. The checkboxes give Claude a place to record progress that is durable, and
give you a place to check whether the recorded progress is real.

**`docs/DECISIONS.md`** stops you relitigating settled questions. When a future session
suggests migrating to the Responses API, the log says why you did not.

**`.claude/skills/`** holds three repeatable prompts. `phase` starts a unit of work
correctly, `verify-phase` checks it adversarially, `evidence-check` guards the one thing
that would actually damage you — a fabricated claim on a public career site. Skills beat
retyping instructions because the instructions get *better* over time; when a session
goes badly, you edit the skill rather than remembering to phrase it differently next time.

### How skills work

Each skill is a **directory** containing a `SKILL.md`. The directory name becomes the
command name:

```
twin/.claude/skills/
├── phase/SKILL.md          →  /phase
├── verify-phase/SKILL.md   →  /verify-phase
└── evidence-check/SKILL.md →  /evidence-check
```

The file name must be exactly `SKILL.md`, uppercase. Claude Code discovers them at
session start, so restart the session after adding or renaming one. Type `/` at the
prompt to confirm all three appear — if one is missing, the directory name or file name
is wrong.

Because they live in `.claude/` inside the repo, they are project-scoped: they exist only
when you run Claude in `twin/`, and they get committed alongside the code. Anything you
want available across all your projects goes in `~/.claude/skills/` instead.

**Invoking them.** `/phase` and `/verify-phase` take the phase number as an argument;
`/evidence-check` takes none:

```
/phase 1
/verify-phase 1
/evidence-check
```

The `$1` in the skill body is replaced by what you type after the command name. Passing
no argument to `/phase` leaves `$1` empty and Claude will ask which phase you mean, so
always include the number.

**Claude can also trigger them itself.** The `description` in each skill's frontmatter is
what Claude matches against — so if you say "let's start phase 4," it may invoke `/phase`
without you typing the command. That is usually helpful. If you would rather a skill only
ever run when you explicitly ask, add `disable-model-invocation: true` to its frontmatter.

**Editing them is the point.** These are plain markdown; change them freely. If a phase
session goes badly because Claude skipped reading a file or ticked a box it should not
have, fix the wording in `phase/SKILL.md` so it cannot happen again. That is more durable
than remembering to prompt differently next time.

**`.claude/settings.json`** encodes permissions once. `uv run pytest`, `uv run ruff` and
read-only git run without asking; `uv add`, commits and launching the app ask first; and
`.env`, key files, `git push`, raw env dumps and **pip** are denied outright. The `deny`
list matters more than the `allow` list — this project holds live API keys, and blocking
pip is what stops a stray `pip install` quietly diverging from `uv.lock`.

---

## The session loop

One phase per session. Eight phases, so eight-ish sessions — Phases 1 and 3 may take two.

**Start clean.** New terminal, new session:

```bash
cd ~/seyi/AI-LLM/ed-donner/twin
claude
```

**Enter plan mode before doing anything.** Press `Shift+Tab` until the mode indicator
reads plan, or launch with `claude --permission-mode plan`. In plan mode Claude can read
and search but cannot edit, which is exactly what you want while it forms an opinion.

**Invoke the phase skill:**

```
/phase 1
```

Claude will read the plan, read the actual code, tell you what it found, and propose an
approach. **Read this properly.** It is the highest-leverage two minutes in the session —
catching a bad assumption here costs nothing, catching it after 300 lines of edits costs
a revert.

**Approve, then switch modes.** `Shift+Tab` to `acceptEdits` so the implementation runs
without a prompt per file. You are still reviewing the diff at the end; you are just not
babysitting each write.

**Verify before you believe it.** When Claude reports done, do not take its word:

```
/verify-phase 1
```

This runs an adversarial pass over the same work. It is deliberately instructed to assume
the code is subtly wrong and to untick checkboxes that do not hold up. Claude marking its
own homework is a real failure mode; this is the cheapest available mitigation.

**Then review the diff yourself:**

```bash
git diff
git add -A && git commit -m "phase 1: restructure summary.txt"
```

Commit per phase. Small, revertible, and each commit maps to a plan section — so six
months from now the history explains itself.

**Then exit.** Do not roll into Phase 2 in the same session. Fresh context per phase
keeps the model reading actual code rather than half-remembering the last phase's
conversation, and keeps you reviewing in units small enough to actually review.

---

## Where this project will try to go wrong

**Phase 1 is where you must be most disciplined.** Claude is being asked to write career
positioning about a person, from thin source material, in a context that rewards
confident prose. That is precisely the setup where a plausible fabricated metric appears
— "reduced regression time by 40%" reads beautifully and would be a serious problem on a
public site a recruiter reads.

The scaffold defends against this three ways: a hard rule in `CLAUDE.md`, an instruction
in the `phase` skill to list needed facts as questions rather than fill them, and the
`evidence-check` skill as a standalone audit. Run `/evidence-check` after Phase 1 and
again before you deploy. Treat every unsourced claim as a bug.

Expect the first pass to come back with a dozen `NEEDS EVIDENCE` markers. That is the
system working. Sit down with your CV and answer them properly — years, team sizes,
frameworks, the actual regression-time number. That is the work that makes the twin
persuasive; no amount of prompt engineering substitutes for it.

**Phase 3 is where the code will break subtly.** Streaming with tool-call accumulation
has a specific trap: the naive implementation works perfectly in every manual test you
will run, and breaks only when a tool call's JSON arrives fragmented across chunks — which
depends on payload size and timing. You will not reliably hit it by hand.

So do not accept Phase 3 on manual testing alone. The plan requires a unit test that
feeds deliberately fragmented tool-call chunks. Insist on it before ticking the phase. If
Claude proposes deferring that test to Phase 7, decline.

**Phase 6 will fight you across Gradio versions.** The current CSS reaches into Gradio
internals, so scoping it under one root ID is not cosmetic tidying — it is what makes
Phase 7's version constraint meaningful. Do these two in order and do not skip the
accessibility checks; keyboard focus and 200% zoom are quick to verify and easy to
silently break.

**Phase 7 has a deployment trap.** Deleting `requirements.txt` breaks Render the moment
it deploys, because Render's default Python build command looks for exactly that file.
Update the Render build command to install from `uv.lock` *before* you merge the
deletion, not after. Verify against a real deploy, not just a local `uv sync` — the whole
point of the phase is that local and production resolve to the same Gradio version.

---

## Habits worth having

**Let it read before it writes.** The single most common cause of bad output is Claude
patching from an assumption instead of the file. The `phase` skill forces a read step,
but if you prompt ad hoc, say "read `app.py` and `tools.py` first" explicitly.

**Watch the context indicator.** When it gets low, finish the thought, commit, and start
a fresh session rather than letting auto-compaction quietly drop the early part of the
conversation. Because the plan lives in a file, a new session loses almost nothing —
that is the whole point of writing it down.

**Correct the file, not just the turn.** When Claude does something you do not want,
resist fixing it only in chat. Add the rule to `CLAUDE.md` or tighten the relevant skill.
Then it is fixed permanently rather than for the next ten minutes.

**Say when the plan is wrong.** You wrote this codebase; the review document did not.
If Claude reports that a phase's assumption does not match the code, believe the code
and edit `docs/PLAN.md`. The plan is a working document, not a contract.

**Keep `/verify-phase` honest.** If it ever comes back with nothing but confirmations
across a large phase, be suspicious rather than pleased. Ask it directly what it tried
to break and what it could not check.

---

## Quick reference

| | |
|---|---|
| Start a phase | `/phase 3` (in plan mode) |
| Check a phase | `/verify-phase 3` |
| Audit career claims | `/evidence-check` |
| Cycle permission mode | `Shift+Tab` |
| Start in plan mode | `claude --permission-mode plan` |
| Resume where you left off | `claude --continue` |
| Pick an older session | `claude --resume` |
| Check config health | `claude doctor` |

Modes worth knowing: **plan** (read-only, for thinking), **acceptEdits** (writes without
prompting, for approved implementation), **default/manual** (asks per action). Skip
`bypassPermissions` on a repo holding live API keys.
