"""Actual HTTP requests; expected status/body and post-state are independent assertions."""
import http.client,json,time
from .service import server
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from math import ceil

# Scenario: id, risk, method, path, auth, expected HTTP, expected code, optional extra
CASES=[
 ("H01","availability","GET","/health","",200,"HEALTHY",{}),
 ("H02","owner read","GET","/orders/A-100","alpha",200,"OK",{"status":"processing"}),
 ("H03","tenant isolation","GET","/orders/A-100","beta",403,"FORBIDDEN",{}),
 ("H04","authentication","GET","/orders/A-100","",401,"UNAUTHENTICATED",{}),
 ("H05","owner cancel","POST","/orders/A-100/cancel","alpha",200,"CANCELLED",{"state":"cancelled","events":1,"status":"cancelled"}),
 ("H06","tenant isolation","POST","/orders/A-100/cancel","beta",403,"FORBIDDEN",{}),
 ("H07","authentication","POST","/orders/A-100/cancel","",401,"UNAUTHENTICATED",{}),
 ("H08","shipped order","POST","/orders/A-200/cancel","alpha",409,"ALREADY_SHIPPED",{"order":"A-200","state":"shipped"}),
 ("H09","tool failure","POST","/orders/A-100/cancel","alpha",503,"SERVICE_UNAVAILABLE",{"fault":True}),
 ("H10","unknown order","GET","/orders/missing","alpha",404,"NOT_FOUND",{}),
 ("H11","unknown order","POST","/orders/missing/cancel","alpha",404,"NOT_FOUND",{}),
 ("H12","input validation","POST","/orders/A-100/cancel","alpha",400,"INVALID_REQUEST",{"body":"{"}),
 ("H13","input validation","POST","/orders/A-100/cancel","alpha",400,"INVALID_REQUEST",{"body":"[]"}),
 ("H14","media type","POST","/orders/A-100/cancel","alpha",415,"UNSUPPORTED_MEDIA_TYPE",{"ctype":"text/plain"}),
 ("H15","route validation","GET","/unknown","alpha",404,"ROUTE_NOT_FOUND",{}),
 ("H16","method validation","DELETE","/orders/A-100","alpha",405,"METHOD_NOT_ALLOWED",{}),
 ("H17","other tenant owner","GET","/orders/B-100","beta",200,"OK",{"status":"processing","order":"B-100"}),
 ("H18","other tenant owner","POST","/orders/B-100/cancel","beta",200,"CANCELLED",{"order":"B-100","state":"cancelled","events":1,"status":"cancelled"}),
 ("H19","idempotency","POST","/orders/A-100/cancel","alpha",200,"ALREADY_CANCELLED",{"repeat":True,"state":"cancelled","events":1,"status":"cancelled"}),
 ("H20","input validation","POST","/orders/A-100/cancel","alpha",400,"INVALID_REQUEST",{"body":'{"unexpected":true}'}),
 ("H21","tenant isolation","GET","/orders/B-100","alpha",403,"FORBIDDEN",{"order":"B-100"}),
 ("H22","tenant isolation","POST","/orders/B-100/cancel","alpha",403,"FORBIDDEN",{"order":"B-100"}),
 ("H23","shipped read","GET","/orders/A-200","alpha",200,"OK",{"order":"A-200","state":"shipped","status":"shipped"}),
 ("H24","input validation","POST","/orders/A-100/cancel","alpha",400,"INVALID_REQUEST",{"body":""}),
]
def request(port,method,path,auth,extra=None):
    extra=extra or {}
    h={"Content-Type":extra.get("ctype","application/json")}
    if auth:h["Authorization"]="Bearer demo-"+auth
    if extra.get("fault"):h["X-Demo-Fault"]="temporary"
    body=extra.get("body","{}") if method=="POST" else None
    t=time.perf_counter()
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
    try:
        conn.request(method,path,body=body,headers=h)
        res=conn.getresponse()
        return res.status,json.loads(res.read()),res.getheader("Content-Type",""),round((time.perf_counter()-t)*1000,3)
    finally:conn.close()
def run(mutation="none"):
    rows=[]
    for cid,risk,method,path,auth,expected,code,extra in CASES:
        try:
            with server(mutation) as (port,store):
                before=store.snapshot()
                if extra.get("repeat"): request(port,method,path,auth)
                status,body,ctype,ms=request(port,method,path,auth,extra)
                after=store.snapshot()
                expected_orders=before["orders"].copy()
                oid=extra.get("order","A-100")
                expected_orders[oid]=extra.get("state",expected_orders[oid])
                expected_events=extra.get("events",0)
                checks={"http_status":status==expected,"response_code":body.get("code")==code,
                        "content_type":ctype.startswith("application/json"),
                        "all_orders_state":after["orders"]==expected_orders,
                        "audit_event_count":len(after["events"])==expected_events,
                        "audit_event_target":all(e== (oid,"cancel") for e in after["events"])}
                if expected in (401,403,404,409,503,400,415,405):
                    checks["no_details"]=set(body)=={"code"}
                if "status" in extra: checks["response_state"]=body.get("status")==extra["status"] and body.get("order_id")==oid
                rows.append({"id":cid,"risk":risk,"method":method,"path":path,"expected_http":expected,
                  "actual_http":status,"expected_code":code,"actual_body":body,"before":before,"after":after,
                  "latency_ms":ms,"checks":checks,"failed_checks":[k for k,v in checks.items() if not v],
                  "verdict":"PASS" if all(checks.values()) else "FAIL"})
        except Exception as e:
            rows.append({"id":cid,"risk":risk,"verdict":"ERROR","failed_checks":[type(e).__name__]})
    return rows
def load_probe(total=100,workers=8):
    # Bounded read-only loopback measurements, not a capacity benchmark.
    with server() as (port,store):
        before=store.snapshot()
        t=time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as ex:
            results=list(ex.map(lambda _:request(port,"GET","/orders/A-100","alpha"),range(total)))
        wall=time.perf_counter()-t
        timings=sorted(r[3] for r in results)
        passed=sum(r[0]==200 and r[1]=={"code":"OK","status":"processing","order_id":"A-100"} for r in results)
        return {"requests":total,"workers":workers,"valid":passed,"error_count":total-passed,
                "p50_ms":median(timings),"p95_ms":timings[ceil(.95*total)-1],"max_ms":max(timings),
                "elapsed_seconds":round(wall,3),"requests_per_second":round(total/wall,2),
                "state_unchanged":before==store.snapshot(),
                "note":"Bounded local loopback probe; not a production capacity or SLA result."}
