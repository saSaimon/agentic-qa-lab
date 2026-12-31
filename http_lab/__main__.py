import argparse,csv,json
from pathlib import Path
from datetime import datetime,timezone
from .contract import run,load_probe,CASES

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mutation",choices=("none","cross_tenant","silent_write","false_success","duplicate_event","all"),default="none")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--load-probe",action="store_true")
    a=p.parse_args()
    rows=run(a.mutation)
    good=sum(x["verdict"]=="PASS" for x in rows)
    failed=sum(x["verdict"]=="FAIL" for x in rows)
    errors=sum(x["verdict"]=="ERROR" for x in rows)
    summary={"case_count":len(CASES),"passed":good,"failed":failed,"errors":errors,
             "coverage":len({x["id"] for x in rows})/len(CASES),
             "gate":"PASS" if good==len(CASES) else "BLOCKED"}
    data={"synthetic":True,"timestamp":datetime.now(timezone.utc).isoformat(),"mutation":a.mutation,
          "summary":summary,"rows":rows}
    if a.load_probe:
        data["load_probe"]=load_probe()
        if data["load_probe"]["error_count"] or not data["load_probe"]["state_unchanged"]:
            summary["gate"]="BLOCKED"
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/"http-report.json").write_text(json.dumps(data,indent=2))
    with (a.output/"http-results.csv").open("w",encoding="utf-8-sig",newline="") as f:
        cols=["id","risk","method","path","expected_http","actual_http","expected_code","actual_body","verdict","failed_checks","latency_ms"]
        w=csv.DictWriter(f,fieldnames=cols,extrasaction="ignore")
        w.writeheader()
        for x in rows:w.writerow({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in x.items()})
    print(json.dumps({"summary":summary,"load_probe":data.get("load_probe")},indent=2))
    return 0 if summary["gate"]=="PASS" else 1
if __name__=="__main__":raise SystemExit(main())
