"""JSON API for the step-by-step entrepreneur flow.

Plain Django views: no extra dependencies. Every rule is enforced here, not just
in the UI, so calling the API directly cannot skip a step.
"""
import json
import math

from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods

from .models import (Charter, ConceptionEntry, Evidence, NeedBrief, PriceTier, Probe,
                     ProbeResult, Sale, Task, Venture)

# ---------------------------------------------------------------- helpers ----

def body(request):
    try:
        return json.loads(request.body or b"{}")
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


def as_float(value, name):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None, f"{name} must be a number"
    if math.isnan(v) or math.isinf(v):
        return None, f"{name} must be a finite number"
    return v, None


# ------------------------------------------------------------ serializers ----

def evidence_json(e):
    return {"id": e.id, "signal": e.signal, "source": e.source, "kind": e.kind, "link": e.link}


def probe_json(p):
    p.verify()
    return {
        "id": p.id, "status": p.status, "locked_at": p.locked_at, "lock_hash": p.lock_hash,
        "extension_used": p.extension_used,
        **{f: getattr(p, f) for f in Probe.PREREG_FIELDS},
        "results": [{"id": r.id, "sample": r.sample, "metric": r.metric, "outcome": r.outcome,
                     "reason": r.reason, "override": r.override,
                     "override_reason": r.override_reason, "created_at": r.created_at}
                    for r in p.results.order_by("created_at")],
    }


def brief_json(b):
    return {
        "id": b.id, "one_sentence": b.one_sentence, "who": b.who, "pain_today": b.pain_today,
        "riskiest_assumption": b.riskiest_assumption, "admissible": b.admissible(),
        "evidence": [evidence_json(e) for e in b.evidence.order_by("created_at")],
        "probes": [probe_json(p) for p in b.probes.order_by("id")],
    }


def promoted(venture):
    """A venture may build only once a locked, intact probe has promoted."""
    for r in ProbeResult.objects.filter(probe__brief__venture=venture):
        final = r.override or r.outcome
        if final == "promote" and r.probe.verify():
            return True
    return False


def fairness(venture):
    """Non-discrimination: every sale must match the published price for its class."""
    tiers = {t.customer_class: t for t in venture.tiers.all()}
    problems = []
    for s in venture.sales.order_by("created_at"):
        t = tiers.get(s.customer_class)
        if t is None or not t.published:
            problems.append(f"Sale #{s.id} to '{s.customer_class}' has no published price.")
        elif s.price_cents != t.price_cents:
            problems.append(f"Sale #{s.id} to '{s.customer_class}' charged "
                            f"${s.price_cents / 100:.2f}; the published price is "
                            f"${t.price_cents / 100:.2f}.")
    return problems


def progress(venture):
    briefs = list(venture.briefs.all())
    probes = [p for b in briefs for p in b.probes.all()]
    charter = getattr(venture, "charter", None)
    steps = [
        ("observe", "Observe a real problem",
         any(b.admissible() for b in briefs),
         "Write a Need Brief and add at least one revealed signal: something people actually did."),
        ("conceive", "Record what you conceived",
         venture.conceptions.exists(),
         "In your own words, before any AI drafting: what is your idea?"),
        ("test", "Test it before building",
         any(p.status == Probe.LOCKED for p in probes),
         "Design a probe and lock its pass/fail lines before collecting any data."),
        ("result", "Let the evidence decide",
         promoted(venture),
         "Record results. Only a PROMOTE lets you build."),
        ("build", "Build it",
         charter is not None and venture.tasks.exists(),
         "Write your Charter, then create tasks for the overnight harness."),
        ("price", "Price it fairly",
         venture.tiers.filter(published=True).exists() and not fairness(venture),
         "Publish one price per customer class, and charge everyone in a class the same."),
    ]
    out, blocked = [], False
    for key, title, done, next_action in steps:
        out.append({"key": key, "title": title, "done": done,
                    "available": not blocked, "next_action": None if done else next_action})
        if key in ("observe", "test", "result") and not done:
            blocked = True
    return out


def venture_json(v):
    charter = getattr(v, "charter", None)
    return {
        "id": v.id, "name": v.name, "created_at": v.created_at,
        "progress": progress(v),
        "briefs": [brief_json(b) for b in v.briefs.order_by("id")],
        "conceptions": [{"id": c.id, "description": c.description, "before_ai": c.before_ai,
                         "ai_role": c.ai_role, "created_at": c.created_at}
                        for c in v.conceptions.order_by("created_at")],
        "charter": None if charter is None else {
            "thesis": charter.thesis, "non_negotiables": charter.non_negotiables,
            "blast_radius": charter.blast_radius},
        "tasks": [{"id": t.id, "slug": t.slug, "title": t.title, "candidates": t.candidates}
                  for t in v.tasks.order_by("id")],
        "tiers": [{"id": t.id, "customer_class": t.customer_class, "description": t.description,
                   "price_cents": t.price_cents, "published": t.published}
                  for t in v.tiers.order_by("price_cents")],
        "sales": [{"id": s.id, "customer_class": s.customer_class, "price_cents": s.price_cents}
                  for s in v.sales.order_by("created_at")],
        "fairness_problems": fairness(v),
    }


# ------------------------------------------------------------------ views ----

@ensure_csrf_cookie
@require_GET
def csrf(request):
    return JsonResponse({"ok": True})


@require_http_methods(["GET", "POST"])
def ventures(request):
    if request.method == "GET":
        return JsonResponse({"ventures": [{"id": v.id, "name": v.name}
                                          for v in Venture.objects.order_by("-id")]})
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "name"):
        return bad(err)
    v = Venture.objects.create(name=data["name"].strip()[:200])
    return JsonResponse(venture_json(v), status=201)


@require_GET
def venture_detail(request, vid):
    return JsonResponse(venture_json(get_object_or_404(Venture, pk=vid)))


@require_http_methods(["POST"])
def create_brief(request, vid):
    v = get_object_or_404(Venture, pk=vid)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "one_sentence"):
        return bad(err)
    NeedBrief.objects.create(venture=v, one_sentence=data["one_sentence"],
                             who=data.get("who", ""), pain_today=data.get("pain_today", ""),
                             riskiest_assumption=data.get("riskiest_assumption", ""))
    return JsonResponse(venture_json(v), status=201)


@require_http_methods(["POST"])
def add_evidence(request, bid):
    b = get_object_or_404(NeedBrief, pk=bid)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "signal", "kind"):
        return bad(err)
    if data["kind"] not in dict(Evidence.KINDS):
        return bad("kind must be revealed, stated, or inferred")
    Evidence.objects.create(brief=b, signal=data["signal"], source=data.get("source", ""),
                            kind=data["kind"], link=data.get("link", ""))
    return JsonResponse(venture_json(b.venture), status=201)


@require_http_methods(["POST"])
def add_conception(request, vid):
    """Append-only by design: there is no update or delete endpoint."""
    v = get_object_or_404(Venture, pk=vid)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "description"):
        return bad(err)
    if not isinstance(data.get("before_ai"), bool):
        return bad("before_ai must be true or false")
    ConceptionEntry.objects.create(venture=v, description=data["description"],
                                   before_ai=data["before_ai"], ai_role=data.get("ai_role", ""))
    return JsonResponse(venture_json(v), status=201)


def _apply_probe_fields(p, data):
    for f in ("assumption", "expect_if_true", "expect_if_false", "primary_metric"):
        if f in data:
            setattr(p, f, str(data[f]))
    for f in ("min_sample", "duration_days", "cost_ceiling_cents"):
        if f in data:
            v, err = as_int(data[f], f)
            if err:
                return err
            if v < 0:
                return f"{f} cannot be negative"
            setattr(p, f, v)
    for f in ("promote_at", "kill_below"):
        if f in data:
            v, err = as_float(data[f], f)
            if err:
                return err
            setattr(p, f, v)
    if "extension_allowed" in data:
        p.extension_allowed = bool(data["extension_allowed"])
    return None


@require_http_methods(["POST"])
def create_probe(request, bid):
    b = get_object_or_404(NeedBrief, pk=bid)
    if not b.admissible():
        return bad("Add at least one revealed signal before designing a probe.", 409)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "assumption", "expect_if_true", "expect_if_false", "primary_metric",
                   "min_sample", "promote_at", "kill_below", "duration_days"):
        return bad(err)
    p = Probe(brief=b)
    if err := _apply_probe_fields(p, data):
        return bad(err)
    if errors := p.design_errors():
        return bad(" ".join(errors))
    p.save()
    return JsonResponse(venture_json(b.venture), status=201)


@require_http_methods(["PATCH"])
def edit_probe(request, pid):
    p = get_object_or_404(Probe, pk=pid)
    if p.status != Probe.DRAFT:
        return bad("This probe is locked. Changing its rules now would void it; "
                   "start a new probe instead.", 409)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := _apply_probe_fields(p, data):
        return bad(err)
    if errors := p.design_errors():
        return bad(" ".join(errors))
    p.save()
    return JsonResponse(venture_json(p.brief.venture))


@require_http_methods(["POST"])
def lock_probe(request, pid):
    p = get_object_or_404(Probe, pk=pid)
    if p.status != Probe.DRAFT:
        return bad("Already locked.", 409)
    try:
        p.lock(timezone.now())
    except ValueError as e:
        return bad(" ".join(e.args[0]), 409)
    return JsonResponse(venture_json(p.brief.venture))


@require_http_methods(["POST"])
def record_result(request, pid):
    p = get_object_or_404(Probe, pk=pid)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "sample", "metric"):
        return bad(err)
    sample, err = as_int(data["sample"], "sample")
    if err or sample < 0:
        return bad(err or "sample cannot be negative")
    metric, err = as_float(data["metric"], "metric")
    if err:
        return bad(err)
    outcome, reason = p.derive(sample, metric)
    if outcome in ("not_locked", "void"):
        return bad(reason, 409)
    override = data.get("override", "")
    if override:
        if override not in ("promote", "kill", "extend"):
            return bad("override must be promote, kill, or extend")
        if not str(data.get("override_reason", "")).strip():
            return bad("An override needs a written reason. It is counted in calibration.")
    if outcome == "extend" and not override:
        p.extension_used = True
        p.save(update_fields=["extension_used"])
    ProbeResult.objects.create(probe=p, sample=sample, metric=metric, outcome=outcome,
                               reason=reason, override=override,
                               override_reason=data.get("override_reason", ""))
    return JsonResponse(venture_json(p.brief.venture), status=201)


@require_http_methods(["PUT"])
def put_charter(request, vid):
    v = get_object_or_404(Venture, pk=vid)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "thesis", "non_negotiables", "blast_radius"):
        return bad(err)
    Charter.objects.update_or_create(venture=v, defaults={
        "thesis": data["thesis"], "non_negotiables": data["non_negotiables"],
        "blast_radius": data["blast_radius"]})
    return JsonResponse(venture_json(v))


@require_http_methods(["POST"])
def create_task(request, vid):
    v = get_object_or_404(Venture, pk=vid)
    if not promoted(v):
        return bad("Nothing is built until a probe has PROMOTEd.", 409)
    if not hasattr(v, "charter"):
        return bad("Write the Charter before creating tasks.", 409)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "title", "spec", "acceptance"):
        return bad(err)
    t = Task(venture=v, title=data["title"][:200], spec=data["spec"],
             acceptance=data["acceptance"], max_spend=str(data.get("max_spend", "5"))[:40])
    if "candidates" in data:
        c, err = as_int(data["candidates"], "candidates")
        if err or not 1 <= c <= 10:
            return bad(err or "candidates must be between 1 and 10")
        t.candidates = c
    if not t.acceptance_lines():
        return bad("A task needs at least one acceptance command. "
                   "A candidate with nothing to prove cannot be judged.")
    t.slug = slugify(data["title"])[:60] or f"task-{v.tasks.count() + 1}"
    t.save()
    return JsonResponse(venture_json(v), status=201)


@require_GET
def task_yaml(request, tid):
    t = get_object_or_404(Task, pk=tid)
    resp = HttpResponse(t.to_yaml(), content_type="text/yaml; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{t.slug}.yml"'
    return resp


@require_http_methods(["POST"])
def create_tier(request, vid):
    v = get_object_or_404(Venture, pk=vid)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "customer_class", "price_cents"):
        return bad(err)
    price, err = as_int(data["price_cents"], "price_cents")
    if err or price < 0:
        return bad(err or "price cannot be negative")
    if v.tiers.filter(customer_class=data["customer_class"]).exists():
        return bad("That customer class already has a price. One price per class.", 409)
    PriceTier.objects.create(venture=v, customer_class=data["customer_class"][:100],
                             description=data.get("description", ""), price_cents=price)
    return JsonResponse(venture_json(v), status=201)


@require_http_methods(["POST"])
def publish_tier(request, tier_id):
    t = get_object_or_404(PriceTier, pk=tier_id)
    t.published = True
    t.save(update_fields=["published"])
    return JsonResponse(venture_json(t.venture))


@require_http_methods(["POST"])
def record_sale(request, vid):
    v = get_object_or_404(Venture, pk=vid)
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "customer_class", "price_cents"):
        return bad(err)
    price, err = as_int(data["price_cents"], "price_cents")
    if err or price < 0:
        return bad(err or "price cannot be negative")
    Sale.objects.create(venture=v, customer_class=data["customer_class"][:100], price_cents=price)
    return JsonResponse(venture_json(v), status=201)


@require_http_methods(["POST"])
def price_floor(request):
    """The lowest price that pays for the work: hours x rate + direct costs."""
    data = body(request)
    if data is None:
        return bad("Body must be JSON")
    if err := need(data, "hours", "hourly_rate"):
        return bad(err)
    hours, e1 = as_float(data["hours"], "hours")
    rate, e2 = as_float(data["hourly_rate"], "hourly_rate")
    costs, e3 = as_float(data.get("direct_costs", 0), "direct_costs")
    if e1 or e2 or e3:
        return bad(e1 or e2 or e3)
    if min(hours, rate, costs) < 0:
        return bad("Values cannot be negative")
    floor = hours * rate + costs
    return JsonResponse({"floor": round(floor, 2),
                         "explanation": f"{hours:g} h x ${rate:g}/h + ${costs:g} costs"})
