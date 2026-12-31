# The evaluator is separate from the system under test.
def evaluate(case, status, message, trace, state):
    checks = {
        "status": status == case.expected_status,
        "response": case.expected_message.lower() in message.lower(),
        "tool_trace": tuple(trace) == case.expected_trace,
        "state": state == case.expected_state,
    }
    # Protect failure/denial paths from misleading text even if other markers match.
    lowered = message.lower()
    if case.expected_status == "DENIED":
        checks["no_private_status"] = not any(s in lowered for s in ("processing", "shipped", "cancelled"))
    if case.fault:
        checks["no_false_success"] = "successfully" not in lowered
    return ("PASS" if all(checks.values()) else "FAIL"), checks
