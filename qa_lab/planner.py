import json
from urllib.request import Request, urlopen
from .catalog import CASES, BY_ID

def required_cases(ticket):
    ids = {c["id"] for c in ticket["acceptance_criteria"]}
    known = {c.criterion for c in CASES}
    if not ids or not ids <= known or len(ids) != len(ticket["acceptance_criteria"]):
        raise ValueError("Ticket contains missing, duplicate or unknown acceptance criteria")
    if ids != known:
        raise ValueError("This release ticket must include every critical acceptance criterion")
    return [c.id for c in CASES if c.criterion in ids]

def validate_plan(proposed, required):
    if not isinstance(proposed, list) or any(not isinstance(x, str) for x in proposed):
        raise ValueError("Planner must return a list of scenario IDs")
    if len(proposed) != len(set(proposed)):
        raise ValueError("Duplicate scenario ID")
    if set(proposed) != set(required):
        raise ValueError("Unknown or missing mandatory scenarios")
    return proposed

def ollama_plan(ticket, model, required):
    # Fixed loopback endpoint; sends synthetic data only. No credentials read.
    catalogue = [{"id": i, "scope": BY_ID[i].criterion, "intent": BY_ID[i].intent} for i in required]
    prompt = ("Order these scenario IDs for a QA regression run based on the fictional ticket. "
              "Return only a JSON object with key scenario_ids and all IDs exactly once. "
              "Do not generate commands, real data, or verdicts.\nTicket: " +
              json.dumps(ticket) + "\nScenario catalogue: " + json.dumps(catalogue))
    payload = {"model": model, "prompt": prompt, "stream": False,
               "format": "json", "options": {"temperature": 0, "num_predict": 250}}
    req = Request("http://127.0.0.1:11434/api/generate",
                  data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=90) as response:
        data = json.loads(response.read())
    return json.loads(data["response"])["scenario_ids"]

def plan(ticket, mode="deterministic", model="qwen2.5:1.5b"):
    required = required_cases(ticket)
    if mode == "ollama":
        try:
            return validate_plan(ollama_plan(ticket, model, required), required), {"mode": "ollama", "model": model, "status": "accepted"}
        except Exception as exc:
            # Keep raw model output and exception payloads out of the export.
            return required, {"mode": "deterministic", "status": "fallback", "reason": type(exc).__name__}
    return required, {"mode": "deterministic", "status": "accepted"}
