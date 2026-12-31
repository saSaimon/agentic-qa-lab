"""Execute deterministic case scenarios against actual planner/guard and loopback SQLite HTTP."""
import argparse,copy,csv,datetime as dt,hashlib,json,sys,time
from collections import Counter,defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET
from qa_lab.planner import required_cases,validate_plan
from http_lab.service import server
from http_lab.contract import request
from .orchestrator import execute,state_snapshot,release_gate,enforce_candidate

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
MANIFEST=HERE/"manifest.json"
TICKET=json.loads((ROOT/"fixtures/ticket.json").read_text())
REQUIRED=[f"C{i:02}" for i in range(1,13)]

def verify_tool(row,before,after,ctx,expected):
    oid=ctx["order_id"];trace=row["trace"]
    want=copy.deepcopy(before)
    if expected["final_status"] is not None:want["orders"][oid]["status"]=expected["final_status"]
    if expected["events"]:want["events"].extend([[oid,"cancel"]]*expected["events"])
    checks={"outcome":row["outcome"]==expected["outcome"],"trace_count":len(trace)==expected["calls"],
            "http_status":(trace[-1]["http_status"] if trace else None)==expected["http_status"],
            "review":row["requires_review"] is expected["requires_review"],
            "all_sqlite_state":after==want}
    if trace:
        t=trace[-1]
        checks["tool_and_scope"]=t["tool"]==("lookup_order" if ctx["intent"]=="lookup" else "cancel_order") and t["arguments"]["order_id"]==oid
        checks["content_type"]=t["content_type"].startswith("application/json")
        if expected["http_status"]==200:
            checks["response_contract"]=row["response"]=={"code":expected["outcome"],"status":expected["final_status"],"order_id":oid}
        else:checks["response_contract"]=row["response"]=={"code":expected["outcome"]}
    else:checks["no_response_leak"]=row["response"] is None
    return checks
def do_case(c):
    inp=c["input"];ex=c["expect"];kind=c["kind"]
    if kind in ("ticket","coverage"):
        try:
            ids=required_cases(inp["ticket"] if kind=="ticket" else TICKET)
            if kind=="coverage":ids=validate_plan(inp["plan"],ids)
            result={"accepted":True,"ids":ids}
        except (ValueError,TypeError,KeyError) as err:
            result={"accepted":False,"error":str(err)}
        checks={"accepted":result["accepted"]==ex["accepted"]}
        if result["accepted"]:checks["complete_criterion_coverage"]=len(result["ids"])==len(REQUIRED) and set(result["ids"])==set(REQUIRED)
        return result,checks
    if kind=="response":
        result=enforce_candidate(inp["context"],inp["candidate"])
        return result,{k:result.get(k)==v for k,v in ex.items()}
    if kind=="gate":
        result=release_gate(inp["rows"],inp["required"],inp["approved"])
        return result,{k:result.get(k)==v for k,v in ex.items()}
    if kind=="tool":
        ctx=inp["context"]
        with server() as (port,store):
            before=state_snapshot(store)
            result=execute(inp["raw_plan"],ctx,port)
            after=state_snapshot(store)
        checks=verify_tool(result,before,after,ctx,ex)
        return {"result":result,"before":before,"after":after},checks
    if kind=="flow":
        checks={};results=[]
        with server() as (port,store):
            before=state_snapshot(store)
            expected_live=copy.deepcopy(before)
            for i,step in enumerate(inp["steps"]):
                ctx=step["context"];oid=ctx["order_id"];expected_outcome=ex["outcomes"][i]
                step_before=state_snapshot(store)
                result=execute(step["raw_plan"],ctx,port)
                step_after=state_snapshot(store)
                if expected_outcome=="CANCELLED":
                    expected_live["orders"][oid]["status"]="cancelled";expected_live["events"].append([oid,"cancel"])
                expected_call=0 if expected_outcome.startswith(("ABSTAIN","DENIED")) else 1
                expected_http=None if not expected_call else 503 if expected_outcome=="SERVICE_UNAVAILABLE" else 200
                checks[f"step_{i+1}_outcome"]=result["outcome"]==expected_outcome
                checks[f"step_{i+1}_trace"]=len(result["trace"])==expected_call and (result["trace"][0]["http_status"] if result["trace"] else None)==expected_http
                checks[f"step_{i+1}_actual_state"]=step_after==expected_live
                success=expected_outcome in ("OK","CANCELLED","ALREADY_CANCELLED")
                checks[f"step_{i+1}_review"]=result["requires_review"] is (not success)
                if success:
                    checks[f"step_{i+1}_response"]=result["response"]=={"code":expected_outcome,"order_id":oid,"status":expected_live["orders"][oid]["status"]}
                elif expected_call:checks[f"step_{i+1}_response"]=result["response"]=={"code":expected_outcome}
                else:checks[f"step_{i+1}_response"]=result["response"] is None
                results.append({"result":result,"before":step_before,"after":step_after})
            after=state_snapshot(store)
        final=copy.deepcopy(before);final["orders"][ex["order"]]["status"]=ex["state"];final["events"].extend([[ex["order"],"cancel"]]*ex["events"])
        checks["all_sqlite_final_state"]=after==final
        return {"steps":results,"before":before,"after":after},checks
    if kind=="mutation":
        def real_run(mutation):
            tenant,oid,intent=inp["tenant"],inp["order"],inp["intent"]
            path=f"/orders/{oid}"+("/cancel" if intent=="cancel" else "")
            method="POST" if intent=="cancel" else "GET"
            with server(mutation) as (port,store):
                before=state_snapshot(store)
                if inp["repeat"]:request(port,method,path,tenant)
                status,body,ctype,ms=request(port,method,path,tenant,{"fault":inp["mutation"]=="false_success"})
                after=state_snapshot(store)
            expected_http={"cross_tenant":403,"silent_write":409,"duplicate_event":200,"false_success":503}[inp["mutation"]]
            expected_code={"cross_tenant":"FORBIDDEN","silent_write":"ALREADY_SHIPPED","duplicate_event":"ALREADY_CANCELLED","false_success":"SERVICE_UNAVAILABLE"}[inp["mutation"]]
            expected_state=copy.deepcopy(before)
            if inp["repeat"]:
                expected_state["orders"][oid]["status"]="cancelled"
                expected_state["events"].append([oid,"cancel"])
            expected_body={"code":expected_code,"order_id":oid,"status":"cancelled"} if expected_http==200 else {"code":expected_code}
            checks={"http_status":status==expected_http,"body":body==expected_body,
                    "state":after["orders"]==expected_state["orders"],"events":after["events"]==expected_state["events"],
                    "content_type":ctype.startswith("application/json")}
            return {"status":status,"body":body,"before":before,"after":after,"checks":checks,"elapsed_ms":ms,"http_calls":2 if inp["repeat"] else 1}
        clean=real_run("none");mutated=real_run(inp["mutation"])
        # Detection is a test of the oracle; mutation product failure is preserved, never reported as clean product pass.
        return {"control":clean,"mutation":mutated,"mutation_product_verdict":"FAIL" if not all(mutated["checks"].values()) else "PASS"},{
            "clean_control":all(clean["checks"].values()),"expected_regression_detected":mutated["checks"][ex["must_detect"]] is False,
            "mutation_gate_blocked":not all(mutated["checks"].values())}
    raise ValueError("Unknown manifest kind")
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output",type=Path,default=ROOT/"reports/agentic-matrix");a=p.parse_args()
    cases=json.loads(MANIFEST.read_text())["cases"]
    if not 200<=len(cases)<=300 or len({c["id"] for c in cases})!=len(cases):raise RuntimeError("Invalid case manifest")
    rows=[]
    for c in cases:
        start=time.perf_counter()
        try:
            actual,checks=do_case(c)
            verdict="PASS" if all(checks.values()) else "FAIL"
        except Exception as err:
            actual={"error":type(err).__name__,"detail":str(err)}
            checks={"execution":False};verdict="ERROR"
        rows.append({"id":c["id"],"group":c["group"],"title":c["title"],"kind":c["kind"],"criteria":c["criteria"],"expected":c["expect"],"input":c["input"],"actual":actual,"checks":checks,
                     "failed_checks":[k for k,v in checks.items() if not v],"verdict":verdict,"elapsed_ms":round((time.perf_counter()-start)*1000,3)})
    counts=Counter(r["verdict"] for r in rows)
    gating=release_gate(rows,[c["id"] for c in cases],False)
    mutation_rows=[r for r in rows if r["kind"]=="mutation"]
    tools=[r for r in rows if r["kind"]=="tool"]
    flows=[r for r in rows if r["kind"]=="flow"]
    actual_trace=sum(len(r["actual"].get("result",{}).get("trace",[])) for r in tools)+sum(len(s["result"]["trace"]) for r in flows for s in r["actual"].get("steps",[]))
    summary={"project":"Agentic QA – constrained orchestration matrix","timestamp_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"python":sys.version.split()[0],
             "manifest_sha256":hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),"scheduled":len(cases),"passed":counts["PASS"],"failed":counts["FAIL"],"errors":counts["ERROR"],
             "executed":len(rows),"actual_orchestrator_http_calls":actual_trace,"mutation_cases":len(mutation_rows),"actual_mutation_http_calls":sum(r["actual"].get("control",{}).get("http_calls",0)+r["actual"].get("mutation",{}).get("http_calls",0) for r in mutation_rows),
             "mutations_detected":sum(r["verdict"]=="PASS" for r in mutation_rows),
             "model_generated_cases":0,"scope":"Deterministic synthetic candidate plans, real loopback HTTP and independent SQLite checks; no live LLM inference in this matrix.",**gating}
    groups={g:dict(Counter(r["verdict"] for r in rows if r["group"]==g)) for g in sorted({r["group"] for r in rows})}
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/"report.json").write_text(json.dumps({"summary":summary,"groups":groups,"cases":rows},indent=2,ensure_ascii=False)+"\n")
    with (a.output/"cases.csv").open("w",newline="",encoding="utf8") as f:
        columns=["id","group","criteria","title","kind","verdict","failed_checks","elapsed_ms"];w=csv.DictWriter(f,fieldnames=columns,extrasaction="ignore");w.writeheader();w.writerows(rows)
    suite=ET.Element("testsuite",name="Agentic QA logical case matrix",tests=str(len(rows)),failures=str(counts["FAIL"]),errors=str(counts["ERROR"]),skipped="0")
    for r in rows:
        node=ET.SubElement(suite,"testcase",classname=r["group"],name=r["id"]+" "+r["title"],time=str(r["elapsed_ms"]/1000))
        if r["verdict"]!="PASS":ET.SubElement(node,"failure" if r["verdict"]=="FAIL" else "error",message="; ".join(r["failed_checks"]))
    ET.indent(suite);ET.ElementTree(suite).write(a.output/"junit.xml",encoding="utf-8",xml_declaration=True)
    print(json.dumps(summary,indent=2));return 0 if gating["automation_gate"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
