"""JSON API behind the Open Buildouts UI.

Every protection is enforced here, not just on screen: free to join, no
non-compete or exclusivity, pay published before work starts, a decision with a
reason inside the review window or the work is accepted, and terms that cannot
change under someone who already agreed to them.
"""
import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods

from .models import (CONTRIBUTOR_BILL_OF_RIGHTS, VOLUNTEER_BILL_OF_RIGHTS, Agreement, Brand,
                     Contribution, Contributor, OptIn, Opportunity)

MAX_REVIEW_DAYS = 30

# ---------------------------------------------------------------- helpers ----

def body(request):
    try:
        data = json.loads(request.body or b"{}")
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def bad(message, status=400):
    return JsonResponse({"error": message}, status=status)


def need(data, *fields):
    missing = [f for f in fields if data.get(f) in (None, "")]
    return f"Missing: {', '.join(missing)}" if missing else None


def as_int(value, name):
    try:
        return int(value), None
    except (TypeError, ValueError):
        return None, f"{name} must be a whole number"


def current_agreement(brand):
    """The latest published version, or None."""
    return brand.agreements.filter(published_at__isnull=False).order_by("-version").first()


def active_optin(contributor, agreement):
    return OptIn.objects.filter(contributor=contributor, agreement=agreement,
                                withdrawn_at__isnull=True).first()


# ------------------------------------------------------------ serializers ----

def agreement_json(a):
    return {"id": a.id, "version": a.version, "brand_terms": a.brand_terms,
            "review_days": a.review_days, "expenses_policy": a.expenses_policy,
            "published": a.published,
            "published_at": a.published_at, "content_hash": a.content_hash,
            "intact": a.intact(), "full_text": a.full_text()}


def opportunity_json(o, with_agreement=False):
    a = current_agreement(o.brand)
    out = {"id": o.id, "title": o.title, "description": o.description,
           "acceptance_criteria": o.acceptance_criteria, "pay_cents": o.pay_cents,
           "kind": o.kind, "requirements": o.requirements, "time_commitment": o.time_commitment,
           "is_open": o.is_open,
           "brand": {"id": o.brand.id, "name": o.brand.name, "nonprofit": o.brand.nonprofit},
           "agreement_version": a.version if a else None}
    if with_agreement and a:
        out["agreement"] = agreement_json(a)
    return out


def contribution_json(c):
    c.settle()
    return {"id": c.id, "opportunity": {"id": c.opportunity.id, "title": c.opportunity.title,
                                        "brand": c.opportunity.brand.name,
                                        "kind": c.opportunity.kind},
            "contributor": {"id": c.contributor.id, "name": c.contributor.name,
                            "contact": c.contributor.contact},
            "work": c.work, "pay_cents": c.pay_cents, "status": c.status, "reason": c.reason,
            "submitted_at": c.submitted_at, "deadline": c.deadline(),
            "decided_at": c.decided_at, "paid_at": c.paid_at,
            "payment_reference": c.payment_reference,
            "agreement_version": c.optin.agreement.version}


def totals(contributions):
    owed = sum(c.pay_cents for c in contributions if c.payable and not c.paid_at)
    paid = sum(c.pay_cents for c in contributions if c.paid_at)
    return {"owed_cents": owed, "paid_cents": paid}


def brand_json(b):
    contributions = [c.settle() for c in Contribution.objects.filter(opportunity__brand=b)
                     .select_related("optin__agreement", "opportunity", "contributor")]
    return {"id": b.id, "name": b.name, "description": b.description, "contact": b.contact,
            "nonprofit": b.nonprofit, "nonprofit_basis": b.nonprofit_basis,
            "agreements": [agreement_json(a) for a in b.agreements.order_by("version")],
            "opportunities": [opportunity_json(o) for o in b.opportunities.order_by("-created_at")],
            "contributions": [contribution_json(c) for c in
                              sorted(contributions, key=lambda c: c.submitted_at, reverse=True)],
            **totals(contributions)}


def contributor_json(p):
    contributions = [c.settle() for c in p.contributions.select_related(
        "optin__agreement", "opportunity__brand")]
    return {"id": p.id, "name": p.name, "contact": p.contact,
            "optins": [{"id": o.id, "brand": o.agreement.brand.name,
                        "brand_id": o.agreement.brand.id, "version": o.agreement.version,
                        "agreement_id": o.agreement.id, "accepted_at": o.accepted_at,
                        "withdrawn_at": o.withdrawn_at}
                       for o in p.optins.select_related("agreement__brand").order_by("-accepted_at")],
            "contributions": [contribution_json(c) for c in
                              sorted(contributions, key=lambda c: c.submitted_at, reverse=True)],
            **totals(contributions)}


# ------------------------------------------------------------------ views ----

@ensure_csrf_cookie
@require_GET
def csrf(request):
    return JsonResponse({"ok": True, "bill_of_rights": CONTRIBUTOR_BILL_OF_RIGHTS,
                         "volunteer_bill_of_rights": VOLUNTEER_BILL_OF_RIGHTS})


@require_GET
def opportunities(request):
    """Open opportunities from brands whose current agreement is published and intact."""
    out = []
    for o in Opportunity.objects.filter(is_open=True).select_related("brand").order_by("-created_at"):
        a = current_agreement(o.brand)
        if a and a.intact():
            out.append(opportunity_json(o))
    return JsonResponse({"opportunities": out})


@require_GET
def opportunity_detail(request, oid):
    return JsonResponse(opportunity_json(get_object_or_404(Opportunity, pk=oid), with_agreement=True))


@require_http_methods(["GET", "POST"])
def brands(request):
    if request.method == "GET":
        return JsonResponse({"brands": [{"id": b.id, "name": b.name}
                                        for b in Brand.objects.order_by("name")]})
    data = body(request)
    if data is None:
        return bad("Body must be a JSON object")
    if err := need(data, "name", "contact", "brand_terms"):
        return bad(err)
    days, err = as_int(data.get("review_days", 7), "review_days")
    if err or not 1 <= days <= MAX_REVIEW_DAYS:
        return bad(err or f"The review window must be 1 to {MAX_REVIEW_DAYS} days")
    nonprofit = data.get("nonprofit", False)
    if not isinstance(nonprofit, bool):
        return bad("nonprofit must be true or false")
    basis = str(data.get("nonprofit_basis", "")).strip()
    if nonprofit and not basis:
        return bad("Say what makes this a nonprofit, for example its tax-exempt status or "
                   "fiscal sponsor. Only nonprofits may ask for volunteers.")
    b = Brand.objects.create(name=data["name"][:200], description=data.get("description", ""),
                             contact=data["contact"][:200], nonprofit=nonprofit,
                             nonprofit_basis=basis[:300] if nonprofit else "")
    Agreement.objects.create(brand=b, version=1, brand_terms=data["brand_terms"], review_days=days,
                             expenses_policy=str(data.get("expenses_policy", "")))
    return JsonResponse(brand_json(b), status=201)


@require_GET
def brand_detail(request, bid):
    return JsonResponse(brand_json(get_object_or_404(Brand, pk=bid)))


@require_http_methods(["PUT"])
def edit_agreement(request, aid):
    a = get_object_or_404(Agreement, pk=aid)
    if a.published:
        return bad("A published agreement can't be changed: people have agreed to it. "
                   "Create a new version instead.", 409)
    data = body(request)
    if data is None:
        return bad("Body must be a JSON object")
    if "brand_terms" in data:
        a.brand_terms = str(data["brand_terms"])
    if "expenses_policy" in data:
        a.expenses_policy = str(data["expenses_policy"])
    if "review_days" in data:
        days, err = as_int(data["review_days"], "review_days")
        if err or not 1 <= days <= MAX_REVIEW_DAYS:
            return bad(err or f"The review window must be 1 to {MAX_REVIEW_DAYS} days")
        a.review_days = days
    a.save()
    return JsonResponse(brand_json(a.brand))


@require_http_methods(["POST"])
def publish_agreement(request, aid):
    a = get_object_or_404(Agreement, pk=aid)
    if a.published:
        return bad("Already published.", 409)
    if not a.brand_terms.strip():
        return bad("Write the brand terms before publishing.")
    if a.brand.nonprofit and not a.expenses_policy.strip():
        return bad("Publish your volunteer expenses policy first: which expenses you reimburse "
                   "and at what rate, or say plainly that none are reimbursed.")
    a.published_at = timezone.now()
    a.content_hash = a.digest()
    a.save()
    return JsonResponse(brand_json(a.brand))


@require_http_methods(["POST"])
def new_version(request, bid):
    b = get_object_or_404(Brand, pk=bid)
    latest = b.agreements.order_by("-version").first()
    if latest and not latest.published:
        return bad("Finish or publish the current draft first.", 409)
    Agreement.objects.create(brand=b, version=(latest.version + 1) if latest else 1,
                             brand_terms=latest.brand_terms if latest else "",
                             review_days=latest.review_days if latest else 7,
                             expenses_policy=latest.expenses_policy if latest else "")
    return JsonResponse(brand_json(b), status=201)


@require_http_methods(["POST"])
def create_opportunity(request, bid):
    b = get_object_or_404(Brand, pk=bid)
    if current_agreement(b) is None:
        return bad("Publish an agreement before posting paid work.", 409)
    data = body(request)
    if data is None:
        return bad("Body must be a JSON object")
    kind = data.get("kind", Opportunity.PAID)
    if kind not in (Opportunity.PAID, Opportunity.VOLUNTEER):
        return bad("kind must be paid or volunteer")
    if err := need(data, "title", "description", "acceptance_criteria"):
        return bad(err)
    if kind == Opportunity.VOLUNTEER:
        if not b.nonprofit:
            return bad("Only nonprofits may ask for volunteers. Unpaid work for a business "
                       "isn't volunteering, and it isn't allowed.", 409)
        pay, err = as_int(data.get("pay_cents", 0), "pay_cents")
        if err or pay != 0:
            return bad(err or "Volunteer opportunities are unpaid. Post paid work as paid.")
    else:
        if err := need(data, "pay_cents"):
            return bad(err)
        pay, err = as_int(data["pay_cents"], "pay_cents")
        if err or pay <= 0:
            return bad(err or "Every paid opportunity must pay something. Unpaid work isn't allowed.")
    Opportunity.objects.create(brand=b, title=data["title"][:200], description=data["description"],
                               acceptance_criteria=data["acceptance_criteria"], pay_cents=pay,
                               kind=kind, requirements=str(data.get("requirements", "")),
                               time_commitment=str(data.get("time_commitment", ""))[:100])
    return JsonResponse(brand_json(b), status=201)


@require_http_methods(["POST"])
def close_opportunity(request, oid):
    o = get_object_or_404(Opportunity, pk=oid)
    o.is_open = False
    o.save(update_fields=["is_open"])
    return JsonResponse(brand_json(o.brand))


@require_http_methods(["POST"])
def contributors(request):
    data = body(request)
    if data is None:
        return bad("Body must be a JSON object")
    if err := need(data, "name", "contact"):
        return bad(err)
    p = Contributor.objects.create(name=data["name"][:200], contact=data["contact"][:200])
    return JsonResponse(contributor_json(p), status=201)


@require_GET
def contributor_detail(request, cid):
    return JsonResponse(contributor_json(get_object_or_404(Contributor, pk=cid)))


@require_http_methods(["POST"])
def opt_in(request):
    """Free, immediate, no permission needed: record exactly what was agreed."""
    data = body(request)
    if data is None:
        return bad("Body must be a JSON object")
    if err := need(data, "contributor", "agreement"):
        return bad(err)
    p = get_object_or_404(Contributor, pk=data["contributor"])
    a = get_object_or_404(Agreement, pk=data["agreement"])
    if not a.published:
        return bad("That agreement hasn't been published.", 409)
    if not a.intact():
        return bad("This agreement's text no longer matches what was published. "
                   "Opt-ins are blocked until the brand publishes a new version.", 409)
    existing = OptIn.objects.filter(contributor=p, agreement=a).first()
    if existing:
        existing.withdrawn_at = None
        existing.save(update_fields=["withdrawn_at"])
    else:
        OptIn.objects.create(contributor=p, agreement=a, agreement_hash=a.content_hash)
    return JsonResponse(contributor_json(p), status=201)


@require_http_methods(["POST"])
def withdraw(request, oid):
    """Leave at any time, no penalty. Work already accepted is still owed."""
    o = get_object_or_404(OptIn, pk=oid)
    if o.withdrawn_at is None:
        o.withdrawn_at = timezone.now()
        o.save(update_fields=["withdrawn_at"])
    return JsonResponse(contributor_json(o.contributor))


@require_http_methods(["POST"])
def contribute(request):
    data = body(request)
    if data is None:
        return bad("Body must be a JSON object")
    if err := need(data, "contributor", "opportunity", "work"):
        return bad(err)
    p = get_object_or_404(Contributor, pk=data["contributor"])
    o = get_object_or_404(Opportunity, pk=data["opportunity"])
    if not o.is_open:
        return bad("This opportunity is closed.", 409)
    a = current_agreement(o.brand)
    if a is None or not a.intact():
        return bad("This brand has no valid published agreement.", 409)
    optin = active_optin(p, a)
    if optin is None:
        return bad(f"Opt in to {o.brand.name}'s current agreement (version {a.version}) first. "
                   "It's free and needs no permission.", 409)
    Contribution.objects.create(opportunity=o, contributor=p, optin=optin,
                                work=str(data["work"]), pay_cents=o.pay_cents)
    return JsonResponse(contributor_json(p), status=201)


@require_http_methods(["POST"])
def decide(request, cid):
    c = get_object_or_404(Contribution, pk=cid).settle()
    if c.status != Contribution.SUBMITTED:
        return bad(f"Already decided: {c.status.replace('_', ' ')}.", 409)
    data = body(request)
    if data is None:
        return bad("Body must be a JSON object")
    decision = data.get("decision")
    if decision not in ("accept", "reject"):
        return bad("decision must be accept or reject")
    reason = str(data.get("reason", "")).strip()
    if decision == "reject" and not reason:
        return bad("A rejection needs a written reason the contributor can see.")
    c.status = Contribution.ACCEPTED if decision == "accept" else Contribution.REJECTED
    c.reason = reason
    c.decided_at = timezone.now()
    c.save(update_fields=["status", "reason", "decided_at"])
    return JsonResponse(brand_json(c.opportunity.brand))


@require_http_methods(["POST"])
def mark_paid(request, cid):
    c = get_object_or_404(Contribution, pk=cid).settle()
    if c.volunteer:
        return bad("Volunteer help isn't paid, so it can't be marked paid.", 409)
    if not c.payable:
        return bad("Only accepted work is payable.", 409)
    if c.paid_at:
        return bad("Already marked paid.", 409)
    data = body(request)
    if data is None:
        return bad("Body must be a JSON object")
    if err := need(data, "reference"):
        return bad("Record how it was paid (for example a transfer reference).")
    c.paid_at = timezone.now()
    c.payment_reference = str(data["reference"])[:200]
    c.save(update_fields=["paid_at", "payment_reference"])
    return JsonResponse(brand_json(c.opportunity.brand))
