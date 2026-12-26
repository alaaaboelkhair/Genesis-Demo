from datetime import date
from importlib.util import find_spec
from unittest import TestCase, skipUnless

from genesis_demo.matching import resolve
from genesis_demo.optimizer import solve
from genesis_demo.research import AS_OF, evidence, load, shortlist, shortest_path


class ResearchTests(TestCase):
    def setUp(self):
        self.data = load()

    def test_review_changes_only_dependent_evidence(self):
        original = shortlist(self.data, "f1")[0]
        rejected = shortlist(load(decisions={("c1", "r1"): "rejected"}), "f1")[0]
        self.assertEqual((original.id, original.score, rejected.id, rejected.score), ("c1", 70, "c1", 50))
        self.assertEqual(rejected.families, ["CRM", "Mandate"])
        self.assertEqual([r["kind"] for r in rejected.routes], ["Contact", "Recorded introducer"])
        self.assertEqual(rejected.routes[1]["hops"], 2)

    def test_new_threshold_keeps_external_record(self):
        rows = shortlist(self.data, "f1", minimum=90)
        self.assertEqual(rows[0].score, 50)
        self.assertIn("r1", [r.id for r in rows])
        approved = load(decisions={("c1", "r1"): "accepted"})
        self.assertEqual(shortlist(approved, "f1", minimum=90)[0].score, 70)

    def test_ambiguous_proposals_and_conflicting_decisions(self):
        pairs = [dict(left_id=left, right_id="r", score="95", decision="proposed")
                 for left in ("c1", "c2")]
        self.assertEqual(resolve(pairs, 80), {})
        pairs[0]["decision"] = "accepted"
        self.assertEqual(resolve(pairs, 80)["r"]["left_id"], "c1")
        pairs[1]["decision"] = "accepted"
        with self.assertRaises(ValueError):
            resolve(pairs, 80)

    def test_shared_location_does_not_merge_beneficiaries(self):
        link = next(p for p in self.data["matches"] if p["right_id"] == "r4")
        self.assertLess(int(link["score"]), 50)
        self.assertIn("beneficiary", link["reason"])

    def test_deadlines_are_inclusive_and_expiry_preserves_crm(self):
        end = date(2026, 9, 30)
        after = date(2026, 10, 1)
        self.assertIn(("c1", "f1", "Mandate"), evidence(self.data, end))
        self.assertNotIn(("c1", "f1", "Mandate"), evidence(self.data, after))
        self.assertIn(("c1", "f1", "CRM"), evidence(self.data, after))
        self.assertNotIn(("m4", "f1", "Mandate"), evidence(self.data))

    def test_closed_entry_only_blocks_that_fund(self):
        self.assertNotIn("c3", {r.id for r in shortlist(self.data, "f1")})
        self.assertIn("c3", {r.id for r in shortlist(self.data, "f2")})
        self.assertNotIn(("c2", "f2", "Research"), evidence(self.data))

    def test_cycles_and_unreachable_nodes(self):
        edges = {"a": {"b", "c"}, "b": {"a", "c"}, "c": {"d"}}
        self.assertEqual(shortest_path(edges, "a", "d"), ("a", "c", "d"))
        self.assertEqual(shortest_path(edges, "a", "e"), ())

    def test_same_shortlist_different_plan(self):
        routes = [route for lead in shortlist(self.data, "f1") for route in lead.routes]
        self.assertEqual(solve(routes, max_per_consultant=1)["total_score"], 120)
        self.assertEqual(solve(routes, max_per_consultant=2)["total_score"], 130)

    @skipUnless(find_spec("relationalai"), "optional PyRel dependency")
    def test_local_pyrel_matches_reference(self):
        for threshold in (80, 90):
            with self.subTest(threshold=threshold):
                self.assertEqual(evidence(self.data, AS_OF, threshold, "pyrel"),
                                 evidence(self.data, AS_OF, threshold))
