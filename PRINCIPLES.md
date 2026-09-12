# Principles

The governing constraints of the Optimal Autopilot. Everything else in this
repository — the blueprint, the harness, the playbooks — is downstream of these.
Where a later document conflicts with this one, this one wins.

---

## The loop

Four days a week, two **cockpit hours** at white heat. The operator is not
coding. The operator is loading the machine: intent, constraints, and the
standard by which the night's work will be judged. Then the operator leaves.

The fleet works the day and clear through the night.

The operator returns to a **candidate solution** — already built, already
tested, already adversarially reviewed, with a verdict attached. The morning is
a *decision*, not a code review. Three-day weekend, and the machine does not rot
while no one is watching.

Repeat until the brand is a running company. Then point the same machine at the
next one.

"Candidate" is load-bearing: it means something already judged it before the
operator saw it.

---

## The trifecta

Three things a human must supply that no machine can infer. They are prompted in
the cockpit hours, and they are the only inputs the fleet obeys.

### 1. The Charter — *what must be true*

The outcome, the constraints, the non-negotiables, the definition of shipped.
The *what*, and just as importantly the *what not*. A Charter that does not
forbid anything has not been written yet.

### 2. The Harness — *how work gets done and proven*

The coded assistance. Environments, tests, gates, scaffolds, fixtures — the
repeatable rails the fleet runs on. The Harness is what makes an overnight run
reproducible instead of lucky.

### 3. The Judge — *who says it is good when no one is there*

The standing verdict criteria. What makes a candidate acceptable, what kills it,
what adversarial review it must survive before it is permitted to reach the
operator's morning. The Judge is the difference between an autopilot and a
random number generator with good manners.

The fleet is the fourth element and is not authored here. It is rented compute
obeying the three.

---

## The principles

### 1. Verification is the product

The scarce resource is the operator's trust-review time, never agent compute.
Code that arrives unverified has *negative* value — it costs more to check than
it would have cost to write. Nothing reaches the morning without evidence
attached.

### 2. The morning artifact is a decision, not a deliverable

Ship, revise, or kill — with reasons — in fifteen minutes of reading. If the
operator is reading diffs at breakfast, the Judge failed and the Judge is what
gets fixed, not the diff.

### 3. Bounded blast radius is what buys the golf

Overnight work lands in isolated branches and sandboxed environments. Nothing
touches production, money, customers, or public channels without the morning
gate. The operator can leave precisely because the machine *cannot* do harm
while they are gone. Every expansion of blast radius must buy its way in.

### 4. Say it once, in a file

Anything explained twice is a bug. Promote it to the Charter or to a playbook.
The cockpit hours produce durable artifacts, never re-explanation. An operator
who is repeating themselves is doing the machine's job.

### 5. Run to exhaustion, not to the clock

Overnight means loop-until-dry: continue until N consecutive rounds surface
nothing new. "It worked for eight hours" is not a result. Convergence is.

### 6. Candidates, plural

Generate several independent attempts, judge them against each other, synthesize
from the winner while grafting what the runners-up got right. One attempt
iterated is what you do when you are present to steer. You will not be present.

### 7. Confusion halts and asks

An agent that does not know must stop and queue a question for the morning —
never improvise. Silent improvisation is how an operator wakes up to debt
instead of a company. A halted run with a good question is a *successful* night.

### 8. Every brand is the same machine, new parameters

Companies are instances, not bespoke projects. If brand #4 is not cheaper than
brand #3, the blueprint is broken. The compounding is the asset; any given brand
is not.

### 9. The three-day weekend is the test

If the system degrades across 72 unattended hours, it is not finished.
Running-without-the-operator is the KPI. Throughput is not.

### 10. Forkable by the next generation

Mechanism separated from parameters. Every rule carries its *why*, because a
rule whose reason is lost cannot be safely broken, and every inheritor will need
to break some of them. A blueprint that cannot be modified is a cage, and this
is meant to be the opposite of a cage.

---

## The eligibility sort

This machine works on **bounded, verifiable** work: features, integrations,
migrations, infrastructure, test coverage, content, data pipelines — anywhere
"done" can be checked by something other than a human's taste.

It does not work where the definition of done is taste or market response. That
work needs the operator in the loop at short intervals, and no quantity of
overnight compute substitutes for it.

Therefore every task is sorted before it is dispatched:

| | **Autopilot-eligible** | **Cockpit-required** |
|---|---|---|
| Definition of done | Machine-checkable | Human judgment |
| Where it runs | Overnight, unattended | The two hours |
| Failure mode | Halts and asks | Operator decides on the spot |
| Examples | Build it, test it, migrate it, wire it up | Is this the right thing to build? Does this feel right? Will anyone pay? |

Getting this sort right is most of the engineering.

Skip it, and the machine will confidently deliver eight hours of beautifully
tested work aimed at the wrong target — which is worse than delivering nothing,
because the operator now has reason to trust it.
