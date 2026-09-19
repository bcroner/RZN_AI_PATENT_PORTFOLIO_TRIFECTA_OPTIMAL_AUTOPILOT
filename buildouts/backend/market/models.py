"""Open opt-in brand buildouts.

A brand publishes an agreement and paid opportunities. Anyone may opt in and
contribute without asking permission. The rules below exist so that opting in
never costs the contributor anything, and finished work is never left unpaid.
"""
import hashlib
from datetime import timedelta

from django.db import models
from django.utils import timezone

# Appended to every agreement. A brand cannot remove or override these.
CONTRIBUTOR_BILL_OF_RIGHTS = [
    "Joining is free. No fee, deposit, or purchase is ever required to opt in.",
    "You may stop contributing at any time, for any reason, with no penalty.",
    "No non-compete: you may work for anyone else, including competitors.",
    "No exclusivity: nothing here limits what else you do.",
    "Every contribution is paid at the rate published before you started it.",
    "Every contribution is accepted or rejected, with a written reason, within the "
    "review window. If no decision is made in time, it is accepted and payment is owed.",
    "These terms can only change in a new version. The version you agreed to is the one "
    "that applies to your work.",
    "This is independent contract work, not employment. Pay is per accepted contribution, "
    "not a guaranteed wage, and you are responsible for your own taxes.",
]


class Brand(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    contact = models.CharField(max_length=200, help_text="How contributors reach the brand about payment")
    created_at = models.DateTimeField(auto_now_add=True)


class Agreement(models.Model):
    """One version of a brand's open agreement. Immutable once published."""

    brand = models.ForeignKey(Brand, on_delete=models.CASCADE, related_name="agreements")
    version = models.PositiveIntegerField()
    brand_terms = models.TextField(help_text="What contributors may do with the brand, and what the brand receives")
    review_days = models.PositiveIntegerField(default=7)
    published_at = models.DateTimeField(null=True, blank=True)
    content_hash = models.CharField(max_length=64, blank=True)

    class Meta:
        unique_together = [("brand", "version")]

    def full_text(self):
        rights = "\n".join(f"{i}. {r}" for i, r in enumerate(CONTRIBUTOR_BILL_OF_RIGHTS, 1))
        return (f"{self.brand.name}: Open Agreement, version {self.version}\n\n"
                f"CONTRIBUTOR BILL OF RIGHTS (cannot be changed by the brand)\n{rights}\n\n"
                f"REVIEW WINDOW: {self.review_days} days\n\n"
                f"BRAND TERMS\n{self.brand_terms}\n")

    def digest(self):
        return hashlib.sha256(self.full_text().encode("utf-8")).hexdigest()

    def intact(self):
        return not self.content_hash or self.digest() == self.content_hash

    @property
    def published(self):
        return self.published_at is not None


class Opportunity(models.Model):
    brand = models.ForeignKey(Brand, on_delete=models.CASCADE, related_name="opportunities")
    title = models.CharField(max_length=200)
    description = models.TextField()
    acceptance_criteria = models.TextField(help_text="How a contribution is judged: stated before anyone starts")
    pay_cents = models.PositiveIntegerField()
    is_open = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Contributor(models.Model):
    name = models.CharField(max_length=200)
    contact = models.CharField(max_length=200, help_text="How the brand pays you")
    created_at = models.DateTimeField(auto_now_add=True)


class OptIn(models.Model):
    """A record of exactly which agreement text a contributor accepted, and when."""

    contributor = models.ForeignKey(Contributor, on_delete=models.CASCADE, related_name="optins")
    agreement = models.ForeignKey(Agreement, on_delete=models.PROTECT, related_name="optins")
    agreement_hash = models.CharField(max_length=64)
    accepted_at = models.DateTimeField(auto_now_add=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("contributor", "agreement")]


class Contribution(models.Model):
    SUBMITTED, ACCEPTED, REJECTED, AUTO_ACCEPTED = "submitted", "accepted", "rejected", "auto_accepted"

    opportunity = models.ForeignKey(Opportunity, on_delete=models.PROTECT, related_name="contributions")
    contributor = models.ForeignKey(Contributor, on_delete=models.PROTECT, related_name="contributions")
    optin = models.ForeignKey(OptIn, on_delete=models.PROTECT, related_name="contributions")
    work = models.TextField(help_text="The contribution itself, or a link to it")
    pay_cents = models.PositiveIntegerField(help_text="The rate locked in when the work was submitted")
    status = models.CharField(max_length=15, default=SUBMITTED)
    reason = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=200, blank=True)

    def deadline(self):
        return self.submitted_at + timedelta(days=self.optin.agreement.review_days)

    def settle(self, now=None):
        """Apply the review window: undecided work past its deadline is accepted."""
        now = now or timezone.now()
        if self.status == self.SUBMITTED and now >= self.deadline():
            self.status = self.AUTO_ACCEPTED
            self.decided_at = self.deadline()
            self.reason = "No decision within the review window, so it was accepted automatically."
            self.save(update_fields=["status", "decided_at", "reason"])
        return self

    @property
    def payable(self):
        return self.status in (self.ACCEPTED, self.AUTO_ACCEPTED)
