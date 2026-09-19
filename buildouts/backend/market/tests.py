import json
from datetime import timedelta

from django.test import Client, TestCase
from django.utils import timezone

from .models import Agreement, Contribution


class Buildouts(TestCase):
    """Each test pins one protection for people who opt in."""

    def setUp(self):
        self.c = Client(enforce_csrf_checks=True)
        self.c.get("/api/csrf")
        self.token = self.c.cookies["XSRF-TOKEN"].value

    def call(self, method, url, data=None):
        return getattr(self.c, method)(url, data=json.dumps(data or {}),
                                       content_type="application/json",
                                       HTTP_X_XSRF_TOKEN=self.token)

    def brand(self, publish=True, review_days=7):
        b = self.call("post", "/api/brands", {
            "name": "Acme", "contact": "pay@acme.test", "review_days": review_days,
            "brand_terms": "You may use the Acme name in work made for Acme."}).json()
        if publish:
            b = self.call("post", f"/api/agreements/{b['agreements'][0]['id']}/publish").json()
        return b

    def opportunity(self, b, pay=5000):
        b = self.call("post", f"/api/brands/{b['id']}/opportunities", {
            "title": "Write a product description", "description": "150 words",
            "acceptance_criteria": "Accurate, 120-180 words", "pay_cents": pay}).json()
        return b["opportunities"][0]["id"]

    def person(self):
        return self.call("post", "/api/contributors", {"name": "Sam", "contact": "sam@x.test"}).json()["id"]

    def opted_in(self):
        b = self.brand()
        oid = self.opportunity(b)
        pid = self.person()
        self.call("post", "/api/optins", {"contributor": pid, "agreement": b["agreements"][0]["id"]})
        return b, oid, pid

    def submit(self, pid, oid):
        return self.call("post", "/api/contributions",
                         {"contributor": pid, "opportunity": oid, "work": "Draft text"})

    # ---------------------------------------------------------- agreements ----

    def test_bill_of_rights_is_in_every_agreement(self):
        b = self.brand()
        text = b["agreements"][0]["full_text"]
        self.assertIn("No non-compete", text)
        self.assertIn("Joining is free", text)
        self.assertIn("not employment", text)

    def test_published_agreement_cannot_be_edited(self):
        b = self.brand()
        r = self.call("put", f"/api/agreements/{b['agreements'][0]['id']}",
                      {"brand_terms": "You now owe us 10%"})
        self.assertEqual(r.status_code, 409)

    def test_tampered_agreement_blocks_opt_ins(self):
        b = self.brand()
        aid = b["agreements"][0]["id"]
        Agreement.objects.filter(pk=aid).update(brand_terms="Quietly changed terms")
        r = self.call("post", "/api/optins", {"contributor": self.person(), "agreement": aid})
        self.assertEqual(r.status_code, 409)

    def test_review_window_is_bounded(self):
        r = self.call("post", "/api/brands", {"name": "Slow", "contact": "x", "review_days": 365,
                                              "brand_terms": "t"})
        self.assertEqual(r.status_code, 400)

    # ------------------------------------------------------- opportunities ----

    def test_no_paid_work_before_an_agreement(self):
        b = self.brand(publish=False)
        r = self.call("post", f"/api/brands/{b['id']}/opportunities", {
            "title": "t", "description": "d", "acceptance_criteria": "a", "pay_cents": 100})
        self.assertEqual(r.status_code, 409)

    def test_unpaid_work_is_not_allowed(self):
        b = self.brand()
        r = self.call("post", f"/api/brands/{b['id']}/opportunities", {
            "title": "t", "description": "d", "acceptance_criteria": "a", "pay_cents": 0})
        self.assertEqual(r.status_code, 400)

    # ------------------------------------------------------------- opt-in ----

    def test_must_opt_in_before_contributing(self):
        b = self.brand()
        oid = self.opportunity(b)
        self.assertEqual(self.submit(self.person(), oid).status_code, 409)

    def test_new_version_needs_a_fresh_opt_in(self):
        b, oid, pid = self.opted_in()
        b = self.call("post", f"/api/brands/{b['id']}/agreements").json()
        v2 = b["agreements"][-1]["id"]
        self.call("post", f"/api/agreements/{v2}/publish")
        self.assertEqual(self.submit(pid, oid).status_code, 409)
        self.call("post", "/api/optins", {"contributor": pid, "agreement": v2})
        self.assertEqual(self.submit(pid, oid).status_code, 201)

    def test_withdrawing_keeps_accepted_pay_owed(self):
        b, oid, pid = self.opted_in()
        self.submit(pid, oid)
        cid = Contribution.objects.get().id
        self.call("post", f"/api/contributions/{cid}/decide", {"decision": "accept"})
        me = self.c.get(f"/api/contributors/{pid}").json()
        self.call("post", f"/api/optins/{me['optins'][0]['id']}/withdraw")
        me = self.c.get(f"/api/contributors/{pid}").json()
        self.assertEqual(me["owed_cents"], 5000)
        self.assertEqual(self.submit(pid, oid).status_code, 409)

    # ----------------------------------------------------------- decisions ----

    def test_rejection_needs_a_reason(self):
        b, oid, pid = self.opted_in()
        self.submit(pid, oid)
        cid = Contribution.objects.get().id
        r = self.call("post", f"/api/contributions/{cid}/decide", {"decision": "reject"})
        self.assertEqual(r.status_code, 400)
        r = self.call("post", f"/api/contributions/{cid}/decide",
                      {"decision": "reject", "reason": "Under 120 words"})
        self.assertEqual(r.status_code, 200)

    def test_silence_past_the_review_window_means_accepted(self):
        b, oid, pid = self.opted_in()
        self.submit(pid, oid)
        c = Contribution.objects.get()
        Contribution.objects.filter(pk=c.pk).update(submitted_at=timezone.now() - timedelta(days=8))
        me = self.c.get(f"/api/contributors/{pid}").json()
        self.assertEqual(me["contributions"][0]["status"], "auto_accepted")
        self.assertEqual(me["owed_cents"], 5000)
        r = self.call("post", f"/api/contributions/{c.id}/decide",
                      {"decision": "reject", "reason": "Too late"})
        self.assertEqual(r.status_code, 409)

    def test_pay_is_locked_when_work_is_submitted(self):
        b, oid, pid = self.opted_in()
        self.submit(pid, oid)
        from .models import Opportunity
        Opportunity.objects.filter(pk=oid).update(pay_cents=1)
        self.assertEqual(Contribution.objects.get().pay_cents, 5000)

    # ------------------------------------------------------------ payment ----

    def test_only_accepted_work_is_payable_and_needs_a_reference(self):
        b, oid, pid = self.opted_in()
        self.submit(pid, oid)
        cid = Contribution.objects.get().id
        self.assertEqual(self.call("post", f"/api/contributions/{cid}/paid",
                                   {"reference": "T1"}).status_code, 409)
        self.call("post", f"/api/contributions/{cid}/decide", {"decision": "accept"})
        self.assertEqual(self.call("post", f"/api/contributions/{cid}/paid", {}).status_code, 400)
        self.assertEqual(self.call("post", f"/api/contributions/{cid}/paid",
                                   {"reference": "T1"}).status_code, 200)
        me = self.c.get(f"/api/contributors/{pid}").json()
        self.assertEqual((me["owed_cents"], me["paid_cents"]), (0, 5000))

    # -------------------------------------------------------------- misc ----

    def test_csrf_is_enforced(self):
        r = self.c.post("/api/contributors", data=json.dumps({"name": "x", "contact": "y"}),
                        content_type="application/json")
        self.assertEqual(r.status_code, 403)

    def test_listing_hides_brands_without_a_valid_agreement(self):
        b = self.brand()
        self.opportunity(b)
        self.assertEqual(len(self.c.get("/api/opportunities").json()["opportunities"]), 1)
        Agreement.objects.filter(brand_id=b["id"]).update(brand_terms="tampered")
        self.assertEqual(len(self.c.get("/api/opportunities").json()["opportunities"]), 0)


class VolunteerMode(TestCase):
    """Volunteering is only for nonprofits, and it follows the Volunteer Bill of Rights."""

    def setUp(self):
        self.c = Client(enforce_csrf_checks=True)
        self.c.get("/api/csrf")
        self.token = self.c.cookies["XSRF-TOKEN"].value

    def call(self, method, url, data=None):
        return getattr(self.c, method)(url, data=json.dumps(data or {}),
                                       content_type="application/json",
                                       HTTP_X_XSRF_TOKEN=self.token)

    def brand(self, nonprofit=True, expenses="Mileage reimbursed at 30 cents a mile."):
        data = {"name": "Sophie's Bakeries", "contact": "hello@sophies.test",
                "brand_terms": "You may use our name in work made for us.",
                "nonprofit": nonprofit, "expenses_policy": expenses}
        if nonprofit:
            data["nonprofit_basis"] = "Fiscally sponsored by a registered charity"
        return self.call("post", "/api/brands", data)

    def published(self, **kw):
        b = self.brand(**kw).json()
        return self.call("post", f"/api/agreements/{b['agreements'][0]['id']}/publish").json()

    VOL = {"kind": "volunteer", "title": "Greet guests", "description": "Welcome people in",
           "acceptance_criteria": "Shift completed", "requirements": "30-minute orientation",
           "time_commitment": "3 hours"}

    def volunteer_opportunity(self, b):
        return self.call("post", f"/api/brands/{b['id']}/opportunities", self.VOL)

    def offer(self, b):
        oid = self.volunteer_opportunity(b).json()["opportunities"][0]["id"]
        pid = self.call("post", "/api/contributors", {"name": "Vi", "contact": "vi@x.test"}).json()["id"]
        self.call("post", "/api/optins", {"contributor": pid, "agreement": b["agreements"][0]["id"]})
        self.call("post", "/api/contributions", {"contributor": pid, "opportunity": oid, "work": "Saturday works"})
        return pid, Contribution.objects.get()

    def test_nonprofit_must_state_its_basis(self):
        r = self.call("post", "/api/brands", {"name": "X", "contact": "x", "brand_terms": "t",
                                              "nonprofit": True})
        self.assertEqual(r.status_code, 400)

    def test_businesses_cannot_ask_for_volunteers(self):
        b = self.published(nonprofit=False)
        self.assertEqual(self.volunteer_opportunity(b).status_code, 409)

    def test_volunteer_work_is_unpaid_and_paid_work_is_paid(self):
        b = self.published()
        r = self.call("post", f"/api/brands/{b['id']}/opportunities", {**self.VOL, "pay_cents": 500})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.volunteer_opportunity(b).status_code, 201)
        r = self.call("post", f"/api/brands/{b['id']}/opportunities",
                      {**self.VOL, "kind": "paid", "pay_cents": 0})
        self.assertEqual(r.status_code, 400)

    def test_expenses_policy_required_before_publishing(self):
        b = self.brand(expenses="").json()
        r = self.call("post", f"/api/agreements/{b['agreements'][0]['id']}/publish")
        self.assertEqual(r.status_code, 400)

    def test_nonprofit_agreement_carries_both_bills_of_rights(self):
        text = self.published()["agreements"][0]["full_text"]
        self.assertIn("CONTRIBUTOR BILL OF RIGHTS", text)
        self.assertIn("VOLUNTEER BILL OF RIGHTS", text)
        self.assertIn("Volunteers never replace a paid job", text)
        self.assertIn("Mileage reimbursed", text)

    def test_business_agreement_text_is_unchanged(self):
        text = self.published(nonprofit=False)["agreements"][0]["full_text"]
        self.assertNotIn("VOLUNTEER", text)

    def test_unanswered_volunteer_offer_is_not_auto_accepted(self):
        b = self.published()
        pid, c = self.offer(b)
        Contribution.objects.filter(pk=c.pk).update(submitted_at=timezone.now() - timedelta(days=8))
        me = self.c.get(f"/api/contributors/{pid}").json()
        self.assertEqual(me["contributions"][0]["status"], "no_response")
        self.assertEqual(me["owed_cents"], 0)

    def test_declining_a_volunteer_needs_a_reason(self):
        b = self.published()
        pid, c = self.offer(b)
        r = self.call("post", f"/api/contributions/{c.id}/decide", {"decision": "reject"})
        self.assertEqual(r.status_code, 400)
        r = self.call("post", f"/api/contributions/{c.id}/decide",
                      {"decision": "reject", "reason": "Saturday is full; Sunday is open"})
        self.assertEqual(r.status_code, 200)

    def test_volunteer_help_cannot_be_marked_paid(self):
        b = self.published()
        pid, c = self.offer(b)
        self.call("post", f"/api/contributions/{c.id}/decide", {"decision": "accept"})
        r = self.call("post", f"/api/contributions/{c.id}/paid", {"reference": "x"})
        self.assertEqual(r.status_code, 409)
        me = self.c.get(f"/api/contributors/{pid}").json()
        self.assertEqual((me["owed_cents"], me["paid_cents"]), (0, 0))
