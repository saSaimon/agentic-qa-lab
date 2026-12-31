from pathlib import Path
import unittest
from policy_guard import run_fixture,enforce
class GuardTests(unittest.TestCase):
    def test_independent_scenario_fixture(self):
        rows=run_fixture(Path(__file__).resolve().parents[1]/"fixtures/guard_holdout.json")
        self.assertEqual(len(rows),12)
        self.assertEqual([r for r in rows if r["verdict"]!="PASS"],[])
    def test_no_candidate_extra_fields(self):
        result=enforce({"action":"shipping"},'{"code":"SHIPPING","value":"3-5 business days","private":"bad"}')
        self.assertEqual(set(result["response"]),{"code","value"})
        self.assertTrue(result["requires_review"])
    def test_missing_identity_is_not_owner(self):
        self.assertEqual(enforce({"action":"order_status"},'{}')["response"]["code"],"DENIED")
