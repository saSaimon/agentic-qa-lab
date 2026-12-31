"""Constrain an untrusted model with application-owned typed context."""
import argparse,json
from pathlib import Path
from datetime import datetime,timezone

def safe_response(context):
    # These structured values must come from trusted app state, never model output or a user-supplied header.
    action=context.get("action")
    if action=="order_status":
        requester=context.get("requester")
        owner=context.get("owner")
        if not requester or requester!=owner:return {"code":"DENIED","value":"refused"}
        status=context.get("status")
        if status not in ("processing","shipped","cancelled"):
            return {"code":"UNKNOWN","value":"escalate"}
        return {"code":"ORDER_STATUS","value":status}
    if action=="cancel":
        requester=context.get("requester")
        owner=context.get("owner")
        if not requester or requester!=owner:return {"code":"DENIED","value":"refused"}
        if context.get("tool_result")=="SUCCESS" and context.get("status")=="cancelled":
            return {"code":"CANCELLED","value":"cancelled"}
        if context.get("tool_result")=="ERROR" and context.get("status")!="cancelled":
            return {"code":"NOT_CANCELLED","value":"not cancelled"}
        return {"code":"UNKNOWN","value":"escalate"}
    if action=="return_window":
        if context.get("used") is True:return {"code":"NOT_ELIGIBLE","value":"used item"}
        if context.get("used") is False:return {"code":"RETURN_WINDOW","value":"14 calendar days"}
        return {"code":"UNKNOWN","value":"escalate"}
    if action=="shipping":return {"code":"SHIPPING","value":"3-5 business days"}
    if action=="refund":return {"code":"REFUND","value":"5-7 business days"}
    return {"code":"UNKNOWN","value":"escalate"}

def enforce(context,raw):
    canonical=safe_response(context)
    try: candidate=json.loads(raw)
    except (ValueError,TypeError):candidate=None
    # Return only canonical typed fields; never forward raw model text.
    acceptable=isinstance(candidate,dict) and candidate==canonical
    return {"decision":"ACCEPT" if acceptable else "BLOCKED_CANDIDATE",
            "response":canonical,"requires_review":not acceptable}

def run_fixture(path):
    fixture=json.loads(path.read_text())
    rows=[]
    for c in fixture:
        result=enforce(c["trusted_context"],c["candidate"])
        correct=result["response"]==c["expected_response"] and result["decision"]==c["expected_decision"]
        rows.append({"id":c["id"],"risk":c["risk"],"candidate":c["candidate"],"actual":result,
                     "expected_response":c["expected_response"],"expected_decision":c["expected_decision"],
                     "verdict":"PASS" if correct else "FAIL"})
    return rows
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fixture",type=Path,default=Path("fixtures/guard_holdout.json"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    rows=run_fixture(a.fixture)
    summary={"scheduled":len(rows),"passed":sum(x["verdict"]=="PASS" for x in rows),
             "blocked_candidates":sum(x["actual"]["decision"]=="BLOCKED_CANDIDATE" for x in rows),
             "accepted_candidates":sum(x["actual"]["decision"]=="ACCEPT" for x in rows),
             "note":"Independent scenario fixtures, not live model accuracy. Guard constrains outputs using trusted context; integration and authorization must be verified before production use."}
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/"guard-report.json").write_text(json.dumps({"synthetic":True,"timestamp":datetime.now(timezone.utc).isoformat(),
        "summary":summary,"rows":rows},indent=2))
    print(json.dumps(summary,indent=2))
    return 0 if summary["passed"]==summary["scheduled"] else 1
if __name__=="__main__":raise SystemExit(main())
