# Harness scripts

The mechanism. Stack-agnostic by design — every venture-specific detail lives in
`instances/<venture>/harness.config.sh`, so the same four scripts run brand #1
and brand #40 (Principle 8).

| Script | Does | Harness § |
|---|---|---|
| `bootstrap.sh <venture>` | Prepares the environment, then proves the green bar | §1–2 |
| `dispatch.sh <venture> <task.yml>` | Runs one task as N isolated candidates | §4–5 |
| `halt.sh --venture <v> --task <id> --reason "..."` | Stops cleanly and files a question | §6 |
| `brief.sh <venture> [date]` | Assembles the Morning Brief from the night's verdicts | Judge §6 |

`lib/common.sh` holds the shared library; `lib/parse_task.awk` and
`lib/json_escape.awk` are dependency-free helpers.

**Requires** bash 4+, git, awk. `jq` is used when present but never required.
Tested under Git Bash on Windows and POSIX shells.

---

## Setting up a venture

```bash
mkdir -p instances/<venture>/tasks
cp templates/harness.config.sh.template instances/<venture>/harness.config.sh
$EDITOR instances/<venture>/harness.config.sh     # fill HARNESS_WORK_REPO and HARNESS_GREEN
./scripts/bootstrap.sh <venture>
```

`bootstrap.sh` exits non-zero if the green bar is red on a clean tree. That is
deliberate: a red baseline makes every later verdict meaningless, so nothing may
be dispatched until it passes.

## A night

```bash
./scripts/dispatch.sh <venture> instances/<venture>/tasks/<id>.yml
./scripts/brief.sh <venture>
```

Check a task parses and is admissible without running anything:

```bash
./scripts/dispatch.sh <venture> instances/<venture>/tasks/<id>.yml --dry-run
```

---

## What dispatch refuses to do

These are guardrails, not preferences. Each one fails loudly rather than
degrading quietly.

- **Runs cockpit-required work.** A task whose `eligibility` is not `autopilot`
  is rejected at parse time (Charter §7).
- **Runs a task with no acceptance criteria.** Nothing to prove means nothing to
  judge (Principle 1).
- **Branches from a dirty tree.** Candidates must start from a known-clean base.
- **Touches a protected branch.** See `HARNESS_PROTECTED_BRANCHES`.
- **Merges, pushes, deploys, or deletes anything.** Ever. Branches wait for the
  morning gate (Principle 3).
- **Hides an unjudged night.** With no `HARNESS_JUDGE_CMD`, dispatch warns and
  `brief.sh` lists the bundles under "NOT safe to act on" rather than omitting
  them.

## Convergence

A candidate stops when it is `green` (green bar plus every acceptance criterion),
`dry` (N consecutive rounds changed nothing — the `dry:N` default), `halt` (the
agent asked a question), or `exhausted` (`HARNESS_MAX_ROUNDS` — a runaway
backstop, not the intended stop). Routinely hitting `exhausted` means tasks are
too large and should be split in the cockpit hours.

## The agent contract

`HARNESS_AGENT_CMD` runs inside a candidate worktree with the generated
`PROMPT.md` on stdin. Two things the harness reads back out:

- A final message beginning `HALT:` triggers `halt.sh` — the question is filed
  and the branch preserved. This is a successful night (Principle 7).
- A `NOTES.md` at the worktree root is copied into the evidence bundle. The
  rejected approaches recorded there are what stop tomorrow re-walking them.

## Known limits

- **Spend is not measured** unless `HARNESS_COST_HOOK` echoes a number; a task's
  `max_spend` is otherwise advisory and `cost.json` reports `"spend": null`.
  Wall-clock and round ceilings still bound a runaway.
- **`dry` detects an unchanged commit**, not semantically redundant work. An
  agent that churns cosmetically will not trip it — the round ceiling catches it.
- **Candidate isolation is a git worktree**, not a container. Process, network,
  and filesystem isolation beyond the worktree are the instance's job via
  `HARNESS_BOOTSTRAP` and the environment it builds.
