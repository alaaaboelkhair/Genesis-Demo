"""Small outreach plans with independently checkable optima."""

from importlib.util import find_spec
from unittest import TestCase, skipUnless

from genesis_demo.optimizer import _enumerate, _highs, solve


def option(investor, consultant, score, hops=1, warm=False):
    return dict(investor=investor, route=f"{consultant or 'Direct'} → {investor}",
                consultant=consultant, score=score, hops=hops, warm=warm)


class OutreachTests(TestCase):
    def setUp(self):
        self.a = option("A", "North", 25, warm=True)
        self.b = option("B", "North", 20, warm=True)
        self.alternate = option("B", "South", 20, 2)
        self.c = option("C", "", 9)
        self.options = [self.a, self.b, self.alternate, self.c]

    def test_cap_changes_route_and_preserves_score(self):
        two = solve(self.options, max_per_consultant=2)
        one = solve(self.options, max_per_consultant=1)
        self.assertEqual(two["selections"], [self.a, self.b, self.c])
        self.assertEqual(one["selections"], [self.a, self.alternate, self.c])
        self.assertEqual(one["total_score"], 54)
        self.assertEqual(two["total_score"], 54)

    def test_shared_consultant_can_make_warm_minimum_infeasible(self):
        self.assertEqual(solve(self.options, min_warm=2),
                         {"status": "infeasible", "selections": [], "total_score": 0})
        self.assertEqual(solve(self.options, max_per_consultant=2, min_warm=2)["status"], "optimal")

    def test_direct_routes_share_no_capacity(self):
        rows = [self.c, option("D", "", 10)]
        self.assertEqual(solve(rows, max_per_consultant=0)["total_score"], 19)

    def test_limits_and_tie_breaks(self):
        self.assertEqual(solve([], min_warm=1)["status"], "infeasible")
        self.assertEqual(solve([])["status"], "optimal")
        self.assertEqual(solve(self.options, max_prospects=1)["selections"], [self.a])
        self.assertEqual(solve([option("X", "", 10, 4), self.c], max_prospects=1)["total_score"], 10)
        with self.assertRaises(ValueError):
            solve(self.options, min_warm=-1)

    @skipUnless(find_spec("highspy"), "optional HiGHS dependency")
    def test_highs_agrees_with_exhaustive_search(self):
        for cap in (1, 2):
            for minimum in (0, 1, 2):
                args = (self.options, 3, cap, minimum)
                actual, expected = _highs(*args), _enumerate(*args)
                self.assertEqual(actual, None if expected is None else list(expected))
