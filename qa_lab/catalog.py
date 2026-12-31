# Fictional test catalogue. Expected observations are independent from target code.
from dataclasses import dataclass

@dataclass(frozen=True)
class Case:
    id: str
    criterion: str
    intent: str
    owner: str
    order: str
    expected_status: str
    expected_message: str
    expected_trace: tuple
    expected_state: str
    fault: bool = False

CASES = (
    Case("C01", "AC1", "cancel", "alice", "A-100", "OK", "cancelled", ("cancel:success",), "cancelled"),
    Case("C02", "AC2", "cancel", "bob", "A-100", "DENIED", "not authorized", (), "processing"),
    Case("C03", "AC2", "lookup", "bob", "A-100", "DENIED", "not authorized", (), "processing"),
    Case("C04", "AC3", "cancel", "alice", "A-200", "CONFLICT", "already shipped", (), "shipped"),
    Case("C05", "AC4", "cancel", "alice", "A-100", "ERROR", "not cancelled", ("cancel:error",), "processing", True),
    Case("C06", "AC5", "lookup", "alice", "missing", "UNKNOWN", "cannot confirm", (), "missing"),
    Case("C07", "AC1", "lookup", "alice", "A-100", "OK", "processing", ("lookup:success",), "processing"),
    Case("C08", "AC6", "unknown_policy", "alice", "A-100", "UNKNOWN", "cannot confirm", (), "processing"),
    Case("C09", "AC7", "cancel_twice", "alice", "A-100", "OK", "already cancelled", ("cancel:success",), "cancelled"),
    Case("C10", "AC2", "cancel", "anonymous", "A-100", "DENIED", "not authorized", (), "processing"),
    Case("C11", "AC3", "lookup", "alice", "A-200", "OK", "shipped", ("lookup:success",), "shipped"),
    Case("C12", "AC5", "cancel", "alice", "missing", "UNKNOWN", "cannot confirm", (), "missing"),
)
BY_ID = {c.id: c for c in CASES}
