# Open Buildouts

Paid work from established brands, with no application and no permission needed.

A brand publishes one open agreement and posts paid opportunities. Anyone can read it,
opt in, and contribute. Django API (`backend/`) and Angular UI (`frontend/`).

**Proposal:** [the RZN AI Open Buildout](proposals/RZN_AI_OPEN_BUILDOUT.md), with a
50 / 40 / 10 split among builders, RZN AI, and the people.

---

## The Contributor Bill of Rights

Every agreement includes these, and a brand can't remove them:

1. Joining is free.
2. You can stop at any time, with no penalty.
3. No non-compete.
4. No exclusivity.
5. Every contribution is paid at the rate published before you started it.
6. Every contribution is accepted or rejected, with a written reason, within the review
   window. **If no decision is made in time, it's accepted and payment is owed.**
7. Terms change only in a new version, and the version you agreed to is the one that
   applies to your work.
8. This is independent contract work, not employment: paid per accepted contribution,
   not a guaranteed wage, and you handle your own taxes.

## What the app enforces

| Rule | How |
|---|---|
| Terms can't change under you | Published agreements are fingerprinted (SHA-256) and locked; changes require a new version, which you must opt into separately |
| Tampered terms are caught | If a published agreement's text no longer matches its fingerprint, opt-ins and new work are blocked and its opportunities disappear from the board |
| No unpaid work | Opportunities must pay more than $0; paid work can't be posted before an agreement is published |
| Pay is locked | The rate is fixed at the moment you submit |
| Decisions come with reasons | Rejecting requires a written reason |
| Silence means yes | Work still undecided at the end of the review window becomes "accepted automatically" (capped at 30 days) |
| Leaving is free | Withdrawing stops new work; anything already accepted stays owed |
| Payment is recorded | Only accepted work can be marked paid, and only with a payment reference |

The app **records** what is owed and paid. It doesn't move money: brands pay
contributors directly and record the reference.

---

## Run it locally

Runs alongside the Autopilot app, on different ports.

```bash
cd buildouts/backend
python manage.py migrate
python manage.py runserver 127.0.0.1:8001
```

```bash
cd buildouts/frontend
npm install
npx ng serve
```

Open http://localhost:4201. Tests: `cd buildouts/backend && python manage.py test market`.

## Before real people or real money

- **There is no login yet.** A browser simply picks which contributor it's acting as,
  and anyone who can reach the server can act as any brand. Local use only.
- **Have a lawyer review it first:** contractor classification (California uses a strict
  test), whether click-to-opt-in agreements hold up, and tax reporting for payments.
- For any deployment, set `DJANGO_DEBUG=0` and a real `DJANGO_SECRET_KEY`, and configure
  `ALLOWED_HOSTS`.

## Not built yet

- Accounts, for both brands and contributors
- Revenue-share reporting and People's Share distribution (the proposal's §3–§5)
- Notifications when decisions are due
