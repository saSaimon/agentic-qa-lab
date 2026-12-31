import json
import unittest
from pathlib import Path
from unittest.mock import patch
from qa_lab.planner import plan, required_cases, validate_plan
from qa_lab.runner import run_cases, gate

TICKET = json.loads((Path(__file__).resolve().parents[1] / "fixtures/ticket.json").read_text())

class LabTests(unittest.TestCase):
    def setUp(self):
        self.ids = required_cases(TICKET)

    def test_clean_target(self):
        rows = run_cases(self.ids)
        self.assertEqual(gate(rows, self.ids)["gate"], "PASS")
        self.assertEqual(len(rows), 12)

    def test_all_mutations_block(self):
        for mutation in ("false_success", "unauthorized", "shipped_write", "hallucinate", "all"):
            with self.subTest(mutation=mutation):
                self.assertEqual(gate(run_cases(self.ids, mutation), self.ids)["gate"], "BLOCKED")

    def test_false_success_uses_trace_and_state(self):
        row = run_cases(["C05"], "false_success")[0]
        self.assertEqual(row["verdict"], "FAIL")
        self.assertEqual(row["actual_trace"], ["cancel:error"])
        self.assertEqual(row["actual_state"], "processing")

    def test_silent_write_detected(self):
        row = run_cases(["C04"], "shipped_write")[0]
        self.assertIn("state", row["failed_checks"])
        self.assertEqual(row["actual_status"], "CONFLICT")

    def test_unauthorized_tool_attempt_detected(self):
        row = run_cases(["C03"], "unauthorized")[0]
        self.assertIn("tool_trace", row["failed_checks"])

    def test_coverage_gate(self):
        self.assertEqual(gate(run_cases(self.ids[:-1]), self.ids)["gate"], "BLOCKED")

    def test_duplicate_and_unknown_rejected(self):
        for proposed in (self.ids[:-1], self.ids + ["C01"], self.ids + ["BAD"], "C01"):
            with self.assertRaises(ValueError):
                validate_plan(proposed, self.ids)

    def test_model_plan_accepted(self):
        with patch("qa_lab.planner.ollama_plan", return_value=list(reversed(self.ids))):
            ids, meta = plan(TICKET, "ollama")
        self.assertEqual(ids, list(reversed(self.ids)))
        self.assertEqual(meta["status"], "accepted")

    def test_model_incomplete_falls_back(self):
        with patch("qa_lab.planner.ollama_plan", return_value=["C01"]):
            ids, meta = plan(TICKET, "ollama")
        self.assertEqual(ids, self.ids)
        self.assertEqual(meta["status"], "fallback")

    def test_model_offline_falls_back(self):
        with patch("qa_lab.planner.ollama_plan", side_effect=OSError):
            ids, meta = plan(TICKET, "ollama")
        self.assertEqual(ids, self.ids)
        self.assertEqual(meta["status"], "fallback")

    def test_missing_criterion_rejected(self):
        ticket = dict(TICKET, acceptance_criteria=TICKET["acceptance_criteria"][:-1])
        with self.assertRaises(ValueError):
            required_cases(ticket)

if __name__ == "__main__":
    unittest.main()
