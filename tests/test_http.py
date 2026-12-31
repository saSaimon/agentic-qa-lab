import unittest
from http_lab.contract import run,load_probe,CASES
class HTTPTests(unittest.TestCase):
    def test_clean_contract(self):
        rows=run()
        self.assertEqual(len(rows),len(CASES))
        self.assertEqual([x for x in rows if x["verdict"]!="PASS"],[])
    def test_each_regression_blocks(self):
        for mutant in ("cross_tenant","silent_write","false_success","duplicate_event","all"):
            with self.subTest(mutant=mutant):
                rows=run(mutant)
                self.assertTrue(any(x["verdict"]=="FAIL" for x in rows))
                self.assertFalse(any(x["verdict"]=="ERROR" for x in rows))
    def test_silent_write_side_effect(self):
        row=next(x for x in run("silent_write") if x["id"]=="H08")
        self.assertEqual(row["actual_http"],409)
        self.assertIn("all_orders_state",row["failed_checks"])
    def test_retry_duplicate_event(self):
        row=next(x for x in run("duplicate_event") if x["id"]=="H19")
        self.assertIn("audit_event_count",row["failed_checks"])
    def test_local_concurrent_read_probe(self):
        report=load_probe(16,4)
        self.assertEqual(report["valid"],16)
        self.assertTrue(report["state_unchanged"])
