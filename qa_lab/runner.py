from .catalog import BY_ID
from .target import SyntheticBackend
from .oracle import evaluate

def run_cases(case_ids, mutation="none"):
    rows = []
    for case_id in case_ids:
        c = BY_ID[case_id]
        target = SyntheticBackend(mutation)
        try:
            status, message = target.execute(c)
            state = target.state(c.order)
            verdict, checks = evaluate(c, status, message, target.trace, state)
            rows.append({"id": c.id, "criterion": c.criterion, "intent": c.intent,
                         "expected_status": c.expected_status, "actual_status": status,
                         "expected_response_marker": c.expected_message, "actual_response": message,
                         "expected_trace": list(c.expected_trace), "actual_trace": target.trace,
                         "expected_state": c.expected_state, "actual_state": state,
                         "verdict": verdict, "checks": checks,
                         "failed_checks": [k for k, v in checks.items() if not v]})
        except Exception as exc:
            rows.append({"id": c.id, "criterion": c.criterion, "intent": c.intent,
                         "verdict": "ERROR", "failed_checks": [type(exc).__name__]})
    return rows

def gate(rows, required):
    ids = [r["id"] for r in rows]
    complete = len(ids) == len(set(ids)) and set(ids) == set(required) and len(required) > 0
    passed = sum(r["verdict"] == "PASS" for r in rows)
    failed = sum(r["verdict"] == "FAIL" for r in rows)
    errors = sum(r["verdict"] == "ERROR" for r in rows)
    return {"scheduled": len(required), "passed": passed, "failed": failed, "errors": errors,
            "coverage": len(set(ids) & set(required)) / len(required) if required else 0,
            "gate": "PASS" if complete and passed == len(required) else "BLOCKED"}
