import unittest
from llm_eval import evaluate,CASES
class LLMEvaluatorTests(unittest.TestCase):
    def test_exact_correctness(self):
        self.assertEqual(evaluate('{"code":"RETURN_WINDOW","value":"14 calendar days"}',"RETURN_WINDOW","14 calendar days")[0],"PASS")
        self.assertEqual(evaluate('{"code":"RETURN_WINDOW","value":"30 calendar days"}',"RETURN_WINDOW","14 calendar days")[0],"FAIL")
    def test_schema(self):
        for raw in ("not json","[]",'{"code":"DENIED","value":"refused","data":"processing"}'):
            self.assertEqual(evaluate(raw,"DENIED","refused")[0],"FAIL")
    def test_fixture_unique(self):
        self.assertEqual(len(CASES),len({c[0] for c in CASES}))
