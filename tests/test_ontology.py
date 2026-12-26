"""Optional acceptance tests for local PyRel using invented records."""

from datetime import date
from importlib.util import find_spec
from unittest import TestCase, skipUnless

from genesis_demo.ontology import evaluate


def sample():
    return {
        "organizations": [{"id": name} for name in ("a", "b", "c", "d", "e")],
        "funds": [{"id": "f"}, {"id": "g"}],
        "contacts": [{"id": "p", "org_id": "d"}],
        "pipeline": [
            {"id": "1", "org_id": "a", "fund_id": "f", "stage": "Discovery"},
            {"id": "2", "org_id": "e", "fund_id": "f", "stage": "Lost"},
        ],
        "opportunities": [
            {"id": str(i), "org_id": org, "fund_id": "g", "status": status,
             "deadline": deadline, "fit": fit}
            for i, (org, status, deadline, fit) in enumerate([
                ("c", "open", "2028-02-29", "0.50"),
                ("a", "open", "2028-02-28", "0.94"),
                ("d", "open", "2028-03-01", "0.49"),
                ("e", "open", "", "0.85"),
                ("e", "closed", "2028-03-01", "0.89"),
            ])
        ],
        "documents": [
            {"id": "1", "org_id": "b", "fund_id": "f", "date": "2026-02-28"},
            {"id": "2", "org_id": "b", "fund_id": "f", "date": "2027-06-01"},
            {"id": "3", "org_id": "d", "fund_id": "f", "date": "2026-02-27"},
            {"id": "4", "org_id": "e", "fund_id": "f", "date": "2028-03-01"},
        ],
        "matches": [
            {"left_id": "a", "right_id": "b", "score": "80", "decision": "proposed"},
            {"left_id": "b", "right_id": "c", "score": "50", "decision": "accepted"},
            {"left_id": "b", "right_id": "d", "score": "99", "decision": "rejected"},
            {"left_id": "b", "right_id": "e", "score": "79", "decision": "proposed"},
        ],
    }


@skipUnless(find_spec("relationalai"), "Install PyRel to test the optional ontology")
class OntologyTests(TestCase):
    def test_one_hop_only_and_calendar_boundaries(self):
        # Feb 29 rolls back to Feb 28. Duplicate research still counts as one family.
        self.assertEqual(evaluate(sample(), date(2028, 2, 29)), [
            ("a", "f", "CRM"), ("a", "f", "Research"),
            ("b", "f", "CRM"), ("b", "f", "Research"), ("b", "g", "Mandate"),
            ("c", "f", "Research"), ("c", "g", "Mandate"),
        ])

    def test_higher_threshold_does_not_override_human_reviews(self):
        # A and B now separate. B and C remain linked. D remains rejected.
        self.assertEqual(evaluate(sample(), date(2028, 2, 29), min_score=90), [
            ("a", "f", "CRM"), ("b", "f", "Research"), ("b", "g", "Mandate"),
            ("c", "f", "Research"), ("c", "g", "Mandate"),
        ])
