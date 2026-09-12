# The Trifecta Templates

Three artifacts. One per leg. Together they are everything a human must supply
that a machine cannot infer — and once written, the fleet needs nothing else.

| Leg | File | Answers | Changes |
|---|---|---|---|
| 1 | [CHARTER](CHARTER.template.md) | What must be true | Rarely — it is the constitution |
| 2 | [HARNESS](HARNESS.template.md) | How work gets done and proven | As the stack evolves |
| 3 | [JUDGE](JUDGE.template.md) | Who says it is good when no one is there | Whenever it is miscalibrated |

Read [PRINCIPLES.md](../PRINCIPLES.md) first. These templates are its mechanism;
the principles are its reasons, and a rule whose reason is lost cannot safely be
broken (Principle 10).

---

## Upstream: finding the work

The trifecta builds what a Charter says to build. Two more templates sit one
step earlier, and gather the evidence for *whether* to write that Charter at all
(PRINCIPLES, "Sensing demand").

| Stage | File | Answers | Written by |
|---|---|---|---|
| Hypothesize | [NEED_BRIEF](NEED_BRIEF.template.md) | Who needs what, and how do we know? | Fleet or operator; judged before probing |
| Test | [PROBE](PROBE.template.md) | Did people actually act on it? | Fleet designs; **operator launches** |

The loop: a Need Brief that survives the Judge gets a Probe. The Probe's pass and
kill thresholds are committed to git before launch. A Probe that clears its bar
becomes a draft Charter in the Morning Brief, and the operator decides.

```bash
mkdir -p instances/<venture>/needs/<id>
cp templates/NEED_BRIEF.template.md instances/<venture>/needs/<id>/NEED.md
cp templates/PROBE.template.md      instances/<venture>/needs/<id>/PROBE.md
```

Most briefs should die at the Judge and most probes at their thresholds. That is
the loop working, not failing.

---

## Starting a venture

```bash
mkdir -p instances/<venture>/{tasks,nights}
cp templates/CHARTER.template.md instances/<venture>/CHARTER.md
cp templates/HARNESS.template.md instances/<venture>/HARNESS.md
cp templates/JUDGE.template.md  instances/<venture>/JUDGE.md
touch instances/<venture>/QUESTIONS.md
```

Fill them **in order**. The Harness cannot be written before the Charter defines
shipped; the Judge cannot be written before the Harness defines green.

Expect the first Charter to take most of one cockpit session. Expect the fourth
venture's Charter to take twenty minutes — that compounding *is* the asset
(Principle 8). If venture #4 is not cheaper than #3, stop and fix the templates
rather than pressing on.

---

## The layout

```
instances/<venture>/
  CHARTER.md          # leg 1 — what must be true
  HARNESS.md          # leg 2 — how it gets done and proven
  JUDGE.md            # leg 3 — what verdict gets rendered
  QUESTIONS.md        # the halt queue; burned down each morning
  needs/<id>/
    NEED.md           # a hypothesis about who needs what
    PROBE.md          # its pre-registered test and results
  tasks/<id>.yml      # dispatched units of overnight work
  nights/<date>/
    BRIEF.md          # the fifteen-minute morning read
    <task-id>/<candidate-n>/   # evidence bundles (Harness §7)
```

---

## The day

**Cockpit hours — two, at white heat.** Read the Brief and decide. Answer
`QUESTIONS.md`. Amend the three artifacts where last night proved them wrong —
anything explained twice becomes a file (Principle 4). Write tomorrow's tasks,
sorting each into autopilot-eligible or cockpit-required (Charter §7). Dispatch.

**Then leave.** Golf. Oysters. The steakhouse. The blast radius in Charter §6 is
precisely what makes this responsible rather than reckless — the fleet works all
day and through the night, and it cannot hurt you while you are gone.

**Morning.** The Brief is waiting. Fifteen minutes. Ship, revise, or kill.

Four days of this. Then a three-day weekend — which is not a perk but the test:
if the system degrades across 72 unattended hours, it is not finished
(Principle 9).

---

## Failure modes, and which file fixes them

| Symptom | Broken leg | Fix |
|---|---|---|
| Reading diffs at breakfast | Judge | Tighten §2 lenses; enforce the §6 one-line limit |
| Woke to work aimed at the wrong thing | Charter | §1 thesis too vague, or §7 misrouted the task |
| Candidates arrive unverifiable | Harness | §2 green bar is not the single source of truth |
| Overturning `SHIP` verdicts often | Judge | Too lax — see calibration §8, row 1 |
| Overriding `KILL` verdicts often | Judge | Too strict — burning nights on good work |
| Night produced nothing and did not ask | Harness | §6 halt protocol not wired, or agent improvised |
| Explaining the same thing every morning | Charter | It was never written down — Principle 4 |
| Venture #4 no cheaper than #3 | Templates | The mechanism is not generalising; fix here, not there |
| Degrades over the weekend | All three | The 72-hour test is the real definition of done |

---

## The one thing these cannot do

The trifecta handles work whose done-ness a machine can check. It does not
handle taste, and it does not handle the market.

Whether anyone wants this, what it should cost, what it should be called, and
whether to build it at all remain cockpit-required forever. No quantity of
overnight compute substitutes, and a Judge that claims otherwise is miscalibrated
in the direction that ends trust.

Build the machine to take everything else off the operator's desk, so the two
hours go entirely to the judgment only a human can supply.
