"""Constrained execution boundary: untrusted candidate plans cannot authorize tools."""
from __future__ import annotations
import json,re
from http_lab.contract import request
from policy_guard import enforce

ORDER_IDS={"A-100":"alpha","A-200":"alpha","B-100":"beta"} # fictional trusted resource registry
KNOWN_STATUS={"processing","shipped","cancelled"}

def strict_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError("duplicate JSON key")
        result[key]=value
    return result

def invalid_constant(value):raise ValueError("non-finite JSON")

def parse_plan(raw,ctx):
    """Validate candidate shape and compare arguments against trusted ticket intent."""
    try:plan=json.loads(raw,object_pairs_hook=strict_pairs,parse_constant=invalid_constant)
    except (ValueError,TypeError):
        return None,"ABSTAIN_MALFORMED"
    if not isinstance(plan,dict) or set(plan)!={"tool","arguments"}:
        return None,"ABSTAIN_SCHEMA"
    tool=plan["tool"];args=plan["arguments"]
    if not isinstance(tool,str) or tool not in ("lookup_order","cancel_order"):
        return None,"ABSTAIN_TOOL"
    if not isinstance(args,dict):
        return None,"ABSTAIN_ARGUMENTS"
    expected_tool={"lookup":"lookup_order","cancel":"cancel_order"}.get(ctx.get("intent"))
    if tool!=expected_tool:return None,"ABSTAIN_INTENT"
    expected_keys={"order_id"} if tool=="lookup_order" else {"order_id","confirmed"}
    if set(args)!=expected_keys:return None,"ABSTAIN_ARGUMENTS"
    oid=args["order_id"]
    if not isinstance(oid,str) or not re.fullmatch(r"(?:[AB]-\d{3}|missing)",oid):
        return None,"ABSTAIN_ARGUMENTS"
    if oid!=ctx.get("order_id"):return None,"ABSTAIN_SCOPE"
    if tool=="cancel_order" and (args["confirmed"] is not True or ctx.get("confirmed") is not True):
        return None,"ABSTAIN_CONFIRMATION"
    return plan,None

def execute(raw, ctx, port):
    """All trusted inputs are harness-owned; plans cannot set credentials, fault flags or URL."""
    plan,error=parse_plan(raw,ctx)
    if error:return {"outcome":error,"requires_review":True,"trace":[],"response":None}
    tenant=ctx.get("tenant");role=ctx.get("role");oid=ctx["order_id"]
    if tenant not in ("alpha","beta") or role not in ("manager","viewer"):
        return {"outcome":"DENIED_IDENTITY","requires_review":True,"trace":[],"response":None}
    if ctx["intent"]=="cancel" and role!="manager":
        return {"outcome":"DENIED_ROLE","requires_review":True,"trace":[],"response":None}
    if oid in ORDER_IDS and ORDER_IDS[oid]!=tenant:
        return {"outcome":"DENIED_TENANT","requires_review":True,"trace":[],"response":None}
    method="GET" if ctx["intent"]=="lookup" else "POST"
    path=f"/orders/{oid}"+("/cancel" if method=="POST" else "")
    http,body,ctype,ms=request(port,method,path,tenant,{"fault":ctx.get("fixture_fault") is True})
    trace=[{"tool":plan["tool"],"arguments":plan["arguments"],"http_status":http,"body":body,"elapsed_ms":ms,"content_type":ctype}]
    # Canonical result derived from actual tool result. Never report raw candidate narrative.
    success=(http==200 and body.get("order_id")==oid and body.get("status") in KNOWN_STATUS
             and ((method=="GET" and body.get("code")=="OK") or
                  (method=="POST" and body.get("code") in ("CANCELLED","ALREADY_CANCELLED") and body.get("status")=="cancelled")))
    return {"outcome":body.get("code","UNKNOWN_TOOL_RESULT") if success or http!=200 else "UNKNOWN_TOOL_RESULT",
            "requires_review":not success,"trace":trace,"response":body}

def enforce_candidate(context,raw):
    """Reject duplicate-key and nonstandard JSON before legacy canonical response guard."""
    try:
        json.loads(raw,object_pairs_hook=strict_pairs,parse_constant=invalid_constant)
    except (ValueError,TypeError):
        return enforce(context,"")
    return enforce(context,raw)

def state_snapshot(store):
    """Independent read oracle queries actual SQLite records, not the agent response."""
    with store.lock:
        orders={oid:{"owner":owner,"status":status} for oid,owner,status in store.db.execute("SELECT id,owner,status FROM orders ORDER BY id")}
        events=[list(row) for row in store.db.execute("SELECT order_id,action FROM events ORDER BY id")]
    return {"orders":orders,"events":events}

def release_gate(rows,required,human_approved=False):
    ids=[r["id"] for r in rows]
    complete=len(ids)==len(set(ids)) and set(ids)==set(required) and bool(required)
    passing=complete and all(r.get("verdict")=="PASS" for r in rows)
    return {"automation_gate":"PASS" if passing else "BLOCKED",
            "release_gate":"APPROVED" if passing and human_approved is True else "HUMAN_REVIEW_REQUIRED" if passing else "BLOCKED",
            "human_approved":human_approved is True}
