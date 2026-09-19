# Open Buildouts

Paid work from established brands, with no application and no permission needed.

A brand publishes one open agreement and posts paid opportunities. Anyone can read it,
opt in, and contribute. Django API (`backend/`) and Angular UI (`frontend/`).

**Proposal:** [the RZN AI Open Buildout](https://github.com/bcroner/RZN_AI_Open_Buildout), with a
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

## Volunteer mode, for nonprofits only

Nonprofit brands can also post **volunteer** opportunities. Volunteering is only for
genuine nonprofits: unpaid work for a business isn't volunteering, and the app refuses it.

- A brand declares itself a nonprofit at creation and states the basis (for example
  tax-exempt status, or a fiscal sponsor). It can't be switched later.
- Nonprofit agreements carry a **Volunteer Bill of Rights** as well: it never costs you to
  help; come and go freely; no non-compete; volunteers never replace a paid job; training
  and safety gear provided free; expenses policy published up front; no faith or political
  conditions; you're told why if your offer isn't taken up; public thanks only with your
  consent; minimal personal data.
- The volunteer expenses policy must be published before the agreement goes live.
- Volunteer roles pay $0; paid roles must pay more than $0.
- **Volunteer offers are never accepted automatically.** Paid work left undecided is
  accepted, so nobody's pay depends on silence. A volunteer offer left undecided is shown as
  "no reply" instead, so nobody ends up on a task without the training it needs.
- Volunteer help can't be marked paid and never counts toward money owed.
- For-profit agreements are unchanged, word for word, so their fingerprints stay valid.

## What the app enforces

| Rule | How |
|---|---|
| Terms can't change under you | Published agreements are fingerprinted (SHA-256) and locked; changes require a new version, which you must opt into separately |
| Tampered terms are caught | If a published agreement's text no longer matches its fingerprint, opt-ins and new work are blocked and its opportunities disappear from the board |
| No unpaid work for businesses | Paid opportunities must pay more than $0; unpaid volunteer roles are allowed only for nonprofits; nothing can be posted before an agreement is published |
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
