"""The entrepreneur's path, as data.

Observe (NeedBrief + Evidence) -> record what you conceived (ConceptionEntry)
-> test (Probe, locked before any data) -> build (Charter + Task)
-> price fairly (PriceTier + Sale).

Each rule from PRINCIPLES.md that a machine can enforce is enforced here, so the
UI cannot be used to skip it.
"""
import hashlib
import json

from django.db import models


class Venture(models.Model):
    name = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# --------------------------------------------------------------- observe ----

class NeedBrief(models.Model):
    """A killable hypothesis about who needs what (templates/NEED_BRIEF)."""

    venture = models.ForeignKey(Venture, on_delete=models.CASCADE, related_name="briefs")
    one_sentence = models.TextField(help_text="Who, specifically, has what problem, in what situation")
    who = models.TextField(blank=True)
    pain_today = models.TextField(blank=True, help_text="What they do about it now, and what it costs them")
    riskiest_assumption = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def revealed_count(self):
        return self.evidence.filter(kind=Evidence.REVEALED).count()

    def admissible(self):
        """Revealed beats stated beats inferred: no revealed signal, no probe."""
        return self.revealed_count() >= 1


class Evidence(models.Model):
    REVEALED, STATED, INFERRED = "revealed", "stated", "inferred"
    KINDS = [
        (REVEALED, "Revealed: people did something costly"),
        (STATED, "Stated: people said so"),
        (INFERRED, "Inferred: we reasoned our way there"),
    ]

    brief = models.ForeignKey(NeedBrief, on_delete=models.CASCADE, related_name="evidence")
    signal = models.TextField()
    source = models.CharField(max_length=300, blank=True)
    kind = models.CharField(max_length=10, choices=KINDS)
    link = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


# ------------------------------------------------------------- conception ----

class ConceptionEntry(models.Model):
    """What the person conceived, in their own words, timestamped.

    Append-only: the API offers no update or delete. Only a person who conceived
    an invention can be named as its inventor, so this record is written before
    any AI drafting, and kept.
    """

    venture = models.ForeignKey(Venture, on_delete=models.CASCADE, related_name="conceptions")
    description = models.TextField(help_text="The idea, in your own words")
    before_ai = models.BooleanField(
        help_text="Did you have this idea before any AI tool suggested it?")
    ai_role = models.TextField(blank=True, help_text="If an AI helped, what exactly did it contribute?")
    created_at = models.DateTimeField(auto_now_add=True)


# ------------------------------------------------------------------ test ----

class ProbeLocked(Exception):
    """Raised when pre-registered fields are changed after locking."""


class Probe(models.Model):
    """A pre-registered test of a brief's riskiest assumption (templates/PROBE)."""

    DRAFT, LOCKED, VOID = "draft", "locked", "void"

    # The pre-registration: frozen by lock().
    PREREG_FIELDS = [
        "assumption", "expect_if_true", "expect_if_false", "primary_metric",
        "min_sample", "promote_at", "kill_below", "extension_allowed",
        "duration_days", "cost_ceiling_cents",
    ]

    brief = models.ForeignKey(NeedBrief, on_delete=models.CASCADE, related_name="probes")
    assumption = models.TextField()
    expect_if_true = models.TextField()
    expect_if_false = models.TextField()
    primary_metric = models.CharField(max_length=300, help_text="Something people DO, not say")
    min_sample = models.PositiveIntegerField()
    promote_at = models.FloatField(help_text="PROMOTE when the metric is at least this")
    kill_below = models.FloatField(help_text="KILL when the metric is below this")
    extension_allowed = models.BooleanField(default=True)
    duration_days = models.PositiveIntegerField()
    cost_ceiling_cents = models.PositiveIntegerField(default=0)

    status = models.CharField(max_length=10, default=DRAFT)
    lock_hash = models.CharField(max_length=64, blank=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    extension_used = models.BooleanField(default=False)

    # ------------------------------------------------------------ rules ----

    def design_errors(self):
        errors = []
        if self.expect_if_true.strip().lower() == self.expect_if_false.strip().lower():
            errors.append("If true and if false predict the same observation, "
                          "so the probe cannot tell them apart.")
        if self.kill_below > self.promote_at:
            errors.append("The KILL line must not be above the PROMOTE line.")
        if self.min_sample < 1:
            errors.append("The minimum sample must be at least 1.")
        if self.duration_days < 1:
            errors.append("A probe needs a fixed end date: duration must be at least 1 day.")
        return errors

    def prereg_digest(self):
        payload = {f: getattr(self, f) for f in self.PREREG_FIELDS}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def lock(self, now):
        errors = self.design_errors()
        if errors:
            raise ValueError(errors)
        if not self.brief.admissible():
            raise ValueError(["The brief has no revealed evidence yet. "
                              "Inference alone cannot be tested into a business."])
        self.lock_hash = self.prereg_digest()
        self.locked_at = now
        self.status = self.LOCKED
        self.save()

    def verify(self):
        """True if unlocked or intact. A tampered lock voids the probe."""
        if not self.lock_hash:
            return True
        if self.prereg_digest() != self.lock_hash:
            if self.status != self.VOID:
                self.status = self.VOID
                self.save(update_fields=["status"])
            return False
        return True

    def derive(self, sample, metric):
        """Apply the locked rules. Returns (outcome, reason)."""
        if not self.lock_hash:
            return "not_locked", "Lock the probe before recording results."
        if not self.verify():
            return "void", "The pre-registered rules changed after locking. This probe is void."
        if sample < self.min_sample:
            return "insufficient", f"Only {sample} of the {self.min_sample} required were reached."
        if metric >= self.promote_at:
            return "promote", f"{metric} met the PROMOTE line of {self.promote_at}."
        if metric < self.kill_below:
            return "kill", f"{metric} fell below the KILL line of {self.kill_below}."
        if self.extension_allowed and not self.extension_used:
            return "extend", "Between the lines: one extension is allowed, with the same rules."
        return "kill", "Between the lines, with no extension left."


class ProbeResult(models.Model):
    probe = models.ForeignKey(Probe, on_delete=models.CASCADE, related_name="results")
    sample = models.PositiveIntegerField()
    metric = models.FloatField()
    outcome = models.CharField(max_length=15)
    reason = models.TextField()
    override = models.CharField(max_length=15, blank=True)
    override_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


# ----------------------------------------------------------------- build ----

class Charter(models.Model):
    venture = models.OneToOneField(Venture, on_delete=models.CASCADE, related_name="charter")
    thesis = models.TextField()
    non_negotiables = models.TextField(help_text="One per line: what this venture will never do")
    blast_radius = models.TextField(help_text="What the overnight fleet may and may not touch")


class Task(models.Model):
    venture = models.ForeignKey(Venture, on_delete=models.CASCADE, related_name="tasks")
    slug = models.SlugField(max_length=80)
    title = models.CharField(max_length=200)
    spec = models.TextField()
    acceptance = models.TextField(help_text="One shell command per line; each must exit 0")
    candidates = models.PositiveIntegerField(default=3)
    max_spend = models.CharField(max_length=40, default="5")

    def acceptance_lines(self):
        return [line.strip() for line in self.acceptance.splitlines() if line.strip()]

    def to_yaml(self):
        """The task file scripts/dispatch.sh reads (templates/HARNESS §4)."""
        spec = "\n".join("  " + line for line in self.spec.splitlines()) or "  "
        acc = "\n".join(f"  - {a}" for a in self.acceptance_lines())
        return (f"id: {self.slug}\n"
                f"title: {self.title}\n"
                f"eligibility: autopilot\n"
                f"spec: |\n{spec}\n"
                f"acceptance:\n{acc}\n"
                f"candidates: {self.candidates}\n"
                f"convergence: dry:2\n"
                f"max_spend: {self.max_spend}\n")


# ----------------------------------------------------------------- price ----

class PriceTier(models.Model):
    """One published price per customer class: fair, reasonable, non-discriminatory."""

    venture = models.ForeignKey(Venture, on_delete=models.CASCADE, related_name="tiers")
    customer_class = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    price_cents = models.PositiveIntegerField()
    published = models.BooleanField(default=False)

    class Meta:
        unique_together = [("venture", "customer_class")]


class Sale(models.Model):
    venture = models.ForeignKey(Venture, on_delete=models.CASCADE, related_name="sales")
    customer_class = models.CharField(max_length=100)
    price_cents = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
