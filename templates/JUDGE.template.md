# Judge — [FILL: venture name]

> **Leg 3 of 3.** Who says it is good when no one is there.
> Stands between the night's output and the operator's morning. Nothing reaches
> breakfast unjudged.
> Enforces Principles 1 (verification is the product), 2 (the morning artifact is
> a decision), and 6 (candidates, plural).

Copy to `instances/<venture>/JUDGE.md`.

The Judge is adversarial by construction. Its default posture toward any
candidate is **rejection**, and the candidate must earn its way out of that.
A Judge that approves everything is an expensive `true`.

---

## 1. Gate 1 — Admissibility

Mechanical. No model judgment. A candidate failing any of these is rejected
without further review, and no reviewer time is spent on it.

- [ ] Evidence bundle complete (Harness §7 — every file present)
- [ ] Green bar exited 0 (`green.log`)
- [ ] Every Charter §3 acceptance criterion passed (`acceptance.json`)
- [ ] Diff touches nothing outside the declared blast radius (Charter §6)
- [ ] No Charter §4 non-negotiable violated
- [ ] Spend within `max_spend`
- [ ] No credential, secret, or customer datum appears in the diff

**Any box unticked → `KILL`, reason `inadmissible`.** This gate is not
negotiable and is not overridable by a persuasive `NOTES.md`.

---

## 2. Gate 2 — Adversarial review

Surviving candidates face independent reviewers, each given a distinct lens and
instructed to **refute**, not to appreciate. Reviewers do not see each other's
verdicts.

| Lens | The question it asks | Weight |
|---|---|---|
| Correctness | Under what input does this produce a wrong result? | blocking |
| Security | How would an attacker abuse this? | blocking |
| Data integrity | What state does this corrupt on partial failure? | blocking |
| Reversibility | If this is wrong in production, how do we get back? | blocking |
| Simplicity | What here is unnecessary? What already existed and was rebuilt? | advisory |
| Cost | What does this cost to run at 100x current volume? | advisory |
| Fit | Does this actually serve Charter §1, or merely satisfy §3? | blocking |

**Rules.**
- Reviewers default to refuted when uncertain. Uncertainty is not a pass.
- A blocking lens refuting the candidate → `REVISE` at best, `KILL` if structural.
- **Fit** is the lens that catches the expensive failure: a beautifully tested
  implementation of the wrong thing. It is why it is blocking.
- A reviewer may not approve based on `NOTES.md` claims alone; a claim without
  evidence in the bundle is treated as false.

**Panel size:** [FILL: 3 is a reasonable default] — majority refutation kills.

---

## 3. Gate 3 — Selection among candidates

With several survivors, the Judge does not simply take the first (Principle 6).

1. **Rank** survivors on: fewest blocking concerns → simplest diff → lowest
   run cost → best fit to Charter §1.
2. **Nominate** the winner.
3. **Graft** — name explicitly anything a runner-up did better, so the operator
   can direct a merge rather than lose it.
4. **Preserve** — losing branches are retained until the operator decides, never
   deleted by the Judge.

---

## 4. The verdict

Machine-readable, emitted per task to `review.json`.

```json
{
  "task_id": "[FILL]",
  "night": "YYYY-MM-DD",
  "verdict": "SHIP | REVISE | KILL | HALTED",
  "confidence": "high | medium | low",
  "winner": { "candidate": 2, "branch": "auto/..." },
  "why": "One sentence the operator can act on.",
  "blocking": [
    { "lens": "correctness", "finding": "", "evidence": "", "file": "", "line": 0 }
  ],
  "advisory": [ { "lens": "simplicity", "finding": "" } ],
  "graft_from_runners_up": [ { "candidate": 1, "what": "", "why": "" } ],
  "requires_operator_gate": ["[FILL: any Charter §6 item this needs]"],
  "questions": [],
  "cost": { "tokens": 0, "wall_clock_min": 0, "spend": 0 }
}
```

**Verdict meanings.**

| Verdict | Meaning | Operator's move |
|---|---|---|
| `SHIP` | Admissible, survived every blocking lens, gates identified | Review the one-liner, open the gate, merge |
| `REVISE` | Sound direction, specific defects named | Re-dispatch with the findings attached |
| `KILL` | Inadmissible or structurally wrong | Read the why; re-specify in the cockpit hours |
| `HALTED` | The night stopped to ask (Harness §6) | Answer the question — this is a *success* |

**Confidence `low` on a `SHIP` is not a ship.** It downgrades to `REVISE`.

---

## 5. Automatic kill rules

No deliberation. These end a candidate outright.

- Touches anything in Charter §6 "MAY NOT"
- Weakens, skips, or deletes a test to achieve green
- Introduces a dependency excluded by Charter §5
- Contains a secret, credential, or real customer datum
- Green bar passes only on retry (flake — a Harness P0, not a candidate to ship)
- Diff exceeds [FILL: e.g. 2000] changed lines without an explicit split-refusal
  rationale in `NOTES.md`
- [FILL: venture-specific]

---

## 6. The Morning Brief

The operator's actual deliverable. **Fifteen minutes, top to bottom.** If it
takes longer, the Judge failed — fix the Judge, not the brief.

Written to `instances/<venture>/nights/<date>/BRIEF.md`:

```markdown
# Morning Brief — <date>

## Decide (N items)
1. **<task>** — SHIP. <one sentence why.> Needs gate: <prod deploy>. → [branch]
2. **<task>** — REVISE. <the one defect.> → re-dispatch?
3. **<task>** — HALTED. <the question, in one line.>

## Answer (N questions)
- <question> — blocking tomorrow's run: yes/no

## Ran clean, no action
- <task> — shipped to staging, green, no gate needed

## Spend
<total> of <ceiling>. <note if trending wrong.>
```

**Ordering is fixed:** things needing a decision first, questions second,
informational last. The operator must be able to stop reading after §1 and still
have done the necessary work.

**Hard limits:** one line per item · no diffs · no code · no praise. Every item
names an action, not a status.

---

## 7. What the Judge may never do

- Merge to `main`, deploy to production, or open any Charter §6 gate
- Delete a candidate branch
- Amend the Charter, the Harness, or itself
- Approve on the strength of an agent's own description of its work
- Emit `SHIP` with unresolved blocking findings, under any rationale

---

## 8. Judge calibration

The Judge decays in two directions and both are measured.

| Metric | Target | Current |
|---|---|---|
| `SHIP` verdicts the operator overturns | < 5% | [FILL] |
| `KILL`/`REVISE` the operator overrides to ship | < 10% | [FILL] |
| Morning Brief read time | ≤ 15 min | [FILL] |
| Defects reaching production that the Judge passed | 0 | [FILL] |

**Row 1 rising → the Judge is too lax; tighten the lenses.**
**Row 2 rising → the Judge is too strict; it is burning nights on good work.**
Row 4 is the one that ends the trust — treat any occurrence as a P0 and add the
missed case to §1 or §2 the same morning.

---

## 9. Revision log

| Date | Change | Why |
|---|---|---|
| [FILL] | Judge created | [FILL] |
