# Harness — [FILL: venture name]

> **Leg 2 of 3.** How work gets done and proven.
> The coded assistance. Rails the fleet runs on, so an overnight result is
> reproducible rather than lucky.
> Enforces Principles 1 (verification is the product), 3 (bounded blast radius),
> 5 (run to exhaustion), and 7 (confusion halts).

Copy to `instances/<venture>/HARNESS.md`. Unlike the Charter, most of this file
is *commands* — if a section contains prose where a command belongs, the Harness
is not finished.

---

## 1. Bootstrap

One command takes a bare machine to a working environment. Not two.

```bash
[FILL: e.g. ./scripts/bootstrap.sh]
```

**Verified working on:** [FILL: OS/runtime versions]
**Time to green from cold:** [FILL] — if this exceeds ~10 minutes, the fleet
wastes a meaningful share of every night on setup.

---

## 2. The green bar

The single command that decides whether the tree is healthy. Exit 0 means
healthy. There is exactly one of these.

```bash
[FILL: e.g. make verify]
```

Composed of:

| Gate | Command | Blocking? | Budget |
|---|---|---|---|
| Build | [FILL] | yes | [FILL] |
| Unit tests | [FILL] | yes | [FILL] |
| Integration tests | [FILL] | yes | [FILL] |
| Lint / format | [FILL] | yes | [FILL] |
| Type check | [FILL] | yes | [FILL] |
| Security scan | [FILL] | yes | [FILL] |
| Performance budget | [FILL] | [FILL] | [FILL] |

**Non-negotiable:** the green bar must be *trustworthy*. A flaky gate is worse
than a missing one — it teaches the fleet, and then the operator, to discount
red. Flakes are P0 and are fixed before any feature work resumes.

---

## 3. Isolation

How the fleet works without being able to do harm (Charter §6).

| | |
|---|---|
| Unit of isolation | [FILL: e.g. one git worktree per candidate] |
| Branch convention | [FILL: e.g. `auto/<date>/<task-slug>/<candidate-n>`] |
| Environment | [FILL: e.g. ephemeral container, seeded DB, no network egress except allowlist] |
| Network allowlist | [FILL] |
| Credentials present | [FILL: least privilege — must match Charter §6] |
| Teardown | [FILL: what is destroyed at end of night, what is retained] |

**Nothing merges to `main` overnight.** Candidates land on branches and wait for
the morning gate.

---

## 4. Task dispatch

The unit of overnight work. One task, N candidates (Principle 6).

```yaml
# instances/<venture>/tasks/<id>.yml
id:            [FILL]
title:         [FILL]
eligibility:   autopilot        # must be autopilot-eligible per Charter §7
spec:          |
  [FILL: what to build, precisely enough that a machine can be wrong about it]
acceptance:                      # machine-checkable; feeds the Judge
  - [FILL: command that must exit 0]
candidates:    3                 # independent attempts
convergence:   dry:2             # see §5
max_spend:     [FILL]            # hard ceiling; exceeded = halt, not overrun
context:
  - [FILL: files, docs, prior art the agent should read first]
```

**Dispatch command:**

```bash
./scripts/dispatch.sh <venture> instances/<venture>/tasks/<id>.yml
```

---

## 5. Convergence — run to exhaustion, not the clock

An overnight run ends on a *criterion*, never on a timer (Principle 5).

| Termination condition | Meaning |
|---|---|
| `dry:N` | N consecutive rounds produced nothing new. **Default and preferred.** |
| `green` | Acceptance criteria pass and adversarial review is clean |
| `halt` | A question needs the operator (§6) |
| `ceiling` | `max_spend` reached — halts, does not silently continue |

A wall-clock cap exists only as a runaway backstop. If runs are routinely
terminating on it, the task was too large and should have been split in the
cockpit hours.

---

## 6. Halt protocol

```bash
./scripts/halt.sh --venture <v> --task <id> --reason "<one line>" [--detail <file>]
```

Appends to `instances/<venture>/QUESTIONS.md` and stops the run cleanly,
preserving the worktree for the operator to inspect.

**Halt, do not guess, when:** a Charter §4 non-negotiable blocks the path · the
spec is ambiguous in a way that changes the build · a Charter §6 gate is needed ·
the same approach has failed three times · `max_spend` is reached.

---

## 7. The evidence bundle

No candidate reaches the operator without this. Unverified work has negative
value (Principle 1).

```
instances/<venture>/nights/<date>/<task-id>/<candidate-n>/
  branch.txt          # where the work lives
  green.log           # full output of §2, with exit code
  acceptance.json     # each criterion -> pass/fail + the command that decided
  diff.patch          # the complete change
  review.json         # the Judge's adversarial verdict (see JUDGE.md)
  cost.json           # tokens, wall time, spend against max_spend
  NOTES.md            # what was tried, what was rejected, and why
```

`NOTES.md` matters more than it looks — the rejected approaches are what stop
the next night from re-walking a dead end.

---

## 8. Instrumentation

| | |
|---|---|
| Run log | [FILL: path//service] |
| Cost tracking | [FILL] |
| Alert on halt | [FILL: how the operator learns at 06:00, not 14:00] |
| Retention | [FILL: how long night artifacts are kept] |

---

## 9. Harness health

The Harness is itself a product with a failure mode: silent decay.

- [ ] Green bar runs clean on a **cold** machine, monthly
- [ ] Flake rate measured and at zero
- [ ] Bootstrap time within §1 budget
- [ ] Three-day-weekend test passed: 72 hours unattended, no degradation (Principle 9)
- [ ] Time from dispatch to first candidate: [FILL] and trending down

---

## 10. Revision log

| Date | Change | Why |
|---|---|---|
| [FILL] | Harness created | [FILL] |
