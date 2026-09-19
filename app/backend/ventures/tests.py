import json

from django.test import Client, TestCase

from .models import Probe


class Api(TestCase):
    """Each test pins one rule from PRINCIPLES.md that the app must enforce."""

    def setUp(self):
        self.c = Client(enforce_csrf_checks=True)
        self.c.get("/api/csrf")
        self.token = self.c.cookies["XSRF-TOKEN"].value

    def call(self, method, url, data=None):
        fn = getattr(self.c, method)
        return fn(url, data=json.dumps(data or {}), content_type="application/json",
                  HTTP_X_XSRF_TOKEN=self.token)

    def venture(self):
        return self.call("post", "/api/ventures", {"name": "Test venture"}).json()["id"]

    def brief(self, vid, revealed=True):
        v = self.call("post", f"/api/ventures/{vid}/briefs",
                      {"one_sentence": "Shop owners retype orders every night"}).json()
        bid = v["briefs"][-1]["id"]
        if revealed:
            self.call("post", f"/api/briefs/{bid}/evidence",
                      {"signal": "Pays a temp to retype orders", "kind": "revealed"})
        return bid

    PROBE = {"assumption": "They will pay", "expect_if_true": "Deposits paid",
             "expect_if_false": "Compliments only", "primary_metric": "Paid pilots",
             "min_sample": 8, "promote_at": 2, "kill_below": 1, "duration_days": 28}

    def locked_probe(self, vid):
        bid = self.brief(vid)
        v = self.call("post", f"/api/briefs/{bid}/probes", self.PROBE).json()
        pid = v["briefs"][-1]["probes"][-1]["id"]
        self.assertEqual(self.call("post", f"/api/probes/{pid}/lock").status_code, 200)
        return pid

    # --------------------------------------------------------------- csrf ----

    def test_post_without_csrf_token_is_rejected(self):
        r = self.c.post("/api/ventures", data=json.dumps({"name": "x"}),
                        content_type="application/json")
        self.assertEqual(r.status_code, 403)

    # ------------------------------------------------------------ observe ----

    def test_inference_alone_cannot_be_probed(self):
        vid = self.venture()
        bid = self.brief(vid, revealed=False)
        self.call("post", f"/api/briefs/{bid}/evidence",
                  {"signal": "Seems likely", "kind": "inferred"})
        r = self.call("post", f"/api/briefs/{bid}/probes", self.PROBE)
        self.assertEqual(r.status_code, 409)

    def test_evidence_kind_must_be_valid(self):
        vid = self.venture()
        bid = self.brief(vid, revealed=False)
        r = self.call("post", f"/api/briefs/{bid}/evidence", {"signal": "x", "kind": "vibes"})
        self.assertEqual(r.status_code, 400)

    # --------------------------------------------------------- conception ----

    def test_conception_log_is_append_only(self):
        vid = self.venture()
        self.call("post", f"/api/ventures/{vid}/conceptions",
                  {"description": "My idea", "before_ai": True})
        for method in ("put", "patch", "delete"):
            r = self.call(method, f"/api/ventures/{vid}/conceptions", {"description": "edited"})
            self.assertEqual(r.status_code, 405, method)

    def test_conception_requires_before_ai_answer(self):
        vid = self.venture()
        r = self.call("post", f"/api/ventures/{vid}/conceptions", {"description": "Idea"})
        self.assertEqual(r.status_code, 400)

    # --------------------------------------------------------------- test ----

    def test_probe_that_cannot_distinguish_is_rejected(self):
        vid = self.venture()
        bid = self.brief(vid)
        bad = {**self.PROBE, "expect_if_false": "Deposits paid"}
        self.assertEqual(self.call("post", f"/api/briefs/{bid}/probes", bad).status_code, 400)

    def test_kill_line_above_promote_line_is_rejected(self):
        vid = self.venture()
        bid = self.brief(vid)
        bad = {**self.PROBE, "kill_below": 5}
        self.assertEqual(self.call("post", f"/api/briefs/{bid}/probes", bad).status_code, 400)

    def test_locked_probe_cannot_be_edited(self):
        pid = self.locked_probe(self.venture())
        r = self.call("patch", f"/api/probes/{pid}", {"promote_at": 1})
        self.assertEqual(r.status_code, 409)

    def test_tampering_with_a_locked_probe_voids_it(self):
        vid = self.venture()
        pid = self.locked_probe(vid)
        # Simulate someone editing the database directly after the lock.
        Probe.objects.filter(pk=pid).update(promote_at=1)
        r = self.call("post", f"/api/probes/{pid}/results", {"sample": 8, "metric": 1})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(Probe.objects.get(pk=pid).status, Probe.VOID)

    def test_results_need_a_lock(self):
        vid = self.venture()
        bid = self.brief(vid)
        v = self.call("post", f"/api/briefs/{bid}/probes", self.PROBE).json()
        pid = v["briefs"][-1]["probes"][-1]["id"]
        r = self.call("post", f"/api/probes/{pid}/results", {"sample": 8, "metric": 3})
        self.assertEqual(r.status_code, 409)

    def outcome(self, pid, sample, metric):
        v = self.call("post", f"/api/probes/{pid}/results",
                      {"sample": sample, "metric": metric}).json()
        return v["briefs"][-1]["probes"][-1]["results"][-1]["outcome"]

    def test_outcomes_follow_the_locked_rules(self):
        vid = self.venture()
        pid = self.locked_probe(vid)
        self.assertEqual(self.outcome(pid, 3, 5), "insufficient")
        self.assertEqual(self.outcome(pid, 8, 0), "kill")
        self.assertEqual(self.outcome(pid, 8, 1), "extend")
        # The single extension is now used: between the lines is a kill.
        self.assertEqual(self.outcome(pid, 8, 1), "kill")
        self.assertEqual(self.outcome(pid, 8, 2), "promote")

    def test_override_needs_a_written_reason(self):
        pid = self.locked_probe(self.venture())
        r = self.call("post", f"/api/probes/{pid}/results",
                      {"sample": 8, "metric": 0, "override": "promote"})
        self.assertEqual(r.status_code, 400)
        r = self.call("post", f"/api/probes/{pid}/results",
                      {"sample": 8, "metric": 0, "override": "promote",
                       "override_reason": "Two deposits arrived the day after the end date"})
        self.assertEqual(r.status_code, 201)

    def test_non_numeric_results_are_rejected(self):
        pid = self.locked_probe(self.venture())
        r = self.call("post", f"/api/probes/{pid}/results", {"sample": 8, "metric": "nan"})
        self.assertEqual(r.status_code, 400)

    # -------------------------------------------------------------- build ----

    CHARTER = {"thesis": "Remove retyping", "non_negotiables": "Never store card data",
               "blast_radius": "Staging only"}
    TASK = {"title": "Order import", "spec": "Import the nightly CSV",
            "acceptance": "make test\npython check_import.py"}

    def test_nothing_is_built_before_a_promote(self):
        vid = self.venture()
        self.locked_probe(vid)
        self.call("put", f"/api/ventures/{vid}/charter", self.CHARTER)
        self.assertEqual(self.call("post", f"/api/ventures/{vid}/tasks", self.TASK).status_code, 409)

    def test_task_requires_charter_and_acceptance(self):
        vid = self.venture()
        pid = self.locked_probe(vid)
        self.outcome(pid, 8, 2)
        self.assertEqual(self.call("post", f"/api/ventures/{vid}/tasks", self.TASK).status_code, 409)
        self.call("put", f"/api/ventures/{vid}/charter", self.CHARTER)
        empty = {**self.TASK, "acceptance": "   \n  "}
        self.assertEqual(self.call("post", f"/api/ventures/{vid}/tasks", empty).status_code, 400)
        self.assertEqual(self.call("post", f"/api/ventures/{vid}/tasks", self.TASK).status_code, 201)

    def test_task_yaml_matches_the_harness_parser(self):
        vid = self.venture()
        self.outcome(self.locked_probe(vid), 8, 2)
        self.call("put", f"/api/ventures/{vid}/charter", self.CHARTER)
        v = self.call("post", f"/api/ventures/{vid}/tasks", self.TASK).json()
        y = self.c.get(f"/api/tasks/{v['tasks'][0]['id']}/yaml").content.decode()
        self.assertIn("eligibility: autopilot", y)
        self.assertIn("  - make test", y)
        self.assertIn("  - python check_import.py", y)
        self.assertIn("id: order-import", y)

    # -------------------------------------------------------------- price ----

    def test_one_price_per_customer_class(self):
        vid = self.venture()
        self.call("post", f"/api/ventures/{vid}/tiers", {"customer_class": "Small business",
                                                         "price_cents": 100000})
        r = self.call("post", f"/api/ventures/{vid}/tiers", {"customer_class": "Small business",
                                                             "price_cents": 50000})
        self.assertEqual(r.status_code, 409)

    def test_charging_one_customer_differently_is_flagged(self):
        vid = self.venture()
        v = self.call("post", f"/api/ventures/{vid}/tiers",
                      {"customer_class": "Small business", "price_cents": 100000}).json()
        self.call("post", f"/api/tiers/{v['tiers'][0]['id']}/publish")
        self.call("post", f"/api/ventures/{vid}/sales",
                  {"customer_class": "Small business", "price_cents": 100000})
        v = self.call("post", f"/api/ventures/{vid}/sales",
                      {"customer_class": "Small business", "price_cents": 60000}).json()
        self.assertEqual(len(v["fairness_problems"]), 1)
        price_step = next(s for s in v["progress"] if s["key"] == "price")
        self.assertFalse(price_step["done"])

    def test_price_floor(self):
        r = self.call("post", "/api/price-floor",
                      {"hours": 10, "hourly_rate": 100, "direct_costs": 50}).json()
        self.assertEqual(r["floor"], 1050)

    # ----------------------------------------------------------- progress ----

    def test_steps_unlock_in_order(self):
        vid = self.venture()
        steps = {s["key"]: s for s in self.c.get(f"/api/ventures/{vid}").json()["progress"]}
        self.assertTrue(steps["observe"]["available"])
        self.assertFalse(steps["test"]["available"])
        self.brief(vid)
        steps = {s["key"]: s for s in self.c.get(f"/api/ventures/{vid}").json()["progress"]}
        self.assertTrue(steps["observe"]["done"])
        self.assertTrue(steps["test"]["available"])
        self.assertFalse(steps["build"]["available"])
