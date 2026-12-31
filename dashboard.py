"""Loopback-only interactive dashboard for independent synthetic QA runs."""
import argparse
import json
import re
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
REPORTS = {
    "qa": ("report.json", "cases"), "http": ("http-report.json", "rows"),
    "llm": ("llm-report.json", "rows"), "guard": ("guard-report.json", "rows"),
    "unit": ("unit-report.json", "rows"),
}
ARCHIVED = [
    ("scenario-clean", "qa", "Ticket simulator · clean"),
    ("scenario-regression", "qa", "Ticket simulator · mutations"),
    ("http-clean", "http", "HTTP & SQLite · clean"),
    ("http-mutations", "http", "HTTP & SQLite · mutations"),
    ("llm", "llm", "Local LLM response evaluation"),
    ("guard-holdout", "guard", "Policy guard · synthetic cases"),
]
ACTIONS = {
    "unit": ("unit", "Framework unit tests", ["-m", "unittest", "discover", "-s", "tests", "-v"]),
    "scenario": ("qa", "Ticket simulator · clean", ["-m", "qa_lab", "--ticket", "fixtures/ticket.json"]),
    "scenario-regression": ("qa", "Ticket simulator · mutations", ["-m", "qa_lab", "--ticket", "fixtures/ticket.json", "--mutation", "all"]),
    "http-clean": ("http", "HTTP & SQLite · clean", ["-m", "http_lab", "--load-probe"]),
    "http-mutations": ("http", "HTTP & SQLite · mutations", ["-m", "http_lab", "--mutation", "all"]),
    "llm": ("llm", "Local LLM response evaluation", ["llm_eval.py", "--model", "qwen2.5:1.5b", "--repeats", "2"]),
    "guard": ("guard", "Policy guard · synthetic cases", ["policy_guard.py"]),
}

def summarize(kind, report):
    s=report.get("summary", {})
    rows=report.get(REPORTS[kind][1], [])
    if kind=="llm":
        counts=s.get("counts",{})
        total=s.get("scheduled",0)
        passed=counts.get("PASS",0); failed=counts.get("FAIL",0); errors=counts.get("ERROR",0)
    elif kind=="guard":
        total=s.get("scheduled",0); passed=s.get("passed",0); failed=total-passed; errors=0
    else:
        total=s.get("scheduled",s.get("case_count",0)); passed=s.get("passed",0)
        failed=s.get("failed",0); errors=s.get("errors",0)
    gate=s.get("gate", "PASS" if total and total==passed else "BLOCKED")
    return {"total":total,"passed":passed,"failed":failed,"errors":errors,"gate":gate,"row_count":len(rows)}

class Dashboard:
    def __init__(self, root=ROOT):
        self.root=Path(root)
        self.token=secrets.token_urlsafe(24)
        self.lock=threading.Lock()
        self.active=None

    def _entries(self):
        entries={}
        for folder,kind,label in ARCHIVED:
            entries["evidence/"+folder]=(self.root/"evidence"/folder,kind,label,"Archived")
        base=self.root/"reports"
        if base.exists():
            for d in base.iterdir():
                if not d.is_dir() or d.is_symlink() or not re.fullmatch(r"ui-[0-9]{8}T[0-9]{6}-[a-f0-9]{6}",d.name):
                    continue
                meta=d/"ui-meta.json"
                if not meta.is_file() or meta.is_symlink(): continue
                try: m=json.loads(meta.read_text())
                except (OSError,ValueError): continue
                action=m.get("action")
                if action not in ACTIONS: continue
                kind,label,_=ACTIONS[action]
                entries["reports/"+d.name]=(d,kind,label,"Local")
        return entries

    def report(self, key):
        entry=self._entries().get(key)
        if entry is None: return None
        folder,kind,label,source=entry
        p=folder/REPORTS[kind][0]
        if not p.is_file() or p.is_symlink(): return None
        try:
            report=json.loads(p.read_text())
        except (OSError, ValueError):return None
        if not report.get("synthetic"):return None
        row_list=report.get(REPORTS[kind][1],[])
        return {"id":key,"kind":kind,"title":label,"source":source,"summary":summarize(kind,report),
                "raw_summary":report.get("summary",{}),"rows":row_list,
                "load_probe":report.get("load_probe"),"timestamp":report.get("timestamp",report.get("timestamp_utc")),
                "model":report.get("model"),"mutation":report.get("mutation"),
                "note":"Synthetic demonstration only; not production sign-off."}

    def state(self):
        with self.lock:
            active=dict(self.active) if self.active else None
        reports=[]
        for key in reversed(list(self._entries())):
            r=self.report(key)
            if r: reports.append({k:r[k] for k in ("id","kind","title","source","summary","timestamp")})
        return {"token":self.token,"python":sys.version.split()[0],"runs":reports,"active":active,
                "actions":[{"id":key,"title":spec[1]} for key,spec in ACTIONS.items()]}

    def start(self, action):
        if action not in ACTIONS: return 400,{"error":"Unknown test action"}
        with self.lock:
            if self.active and self.active["status"]=="running":
                return 409,{"error":"A test is already running"}
            unique=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")+"-"+secrets.token_hex(3)
            key="reports/ui-"+unique
            self.active={"id":key,"action":action,"status":"running","message":"Starting selected suite"}
        threading.Thread(target=self._execute,args=(action,key),daemon=True).start()
        return 202,{"id":key}

    def _execute(self, action, key):
        kind,label,args=ACTIONS[action]
        out=self.root/key
        command=[sys.executable]+args
        if kind!="unit":command+=["--output",str(out)]
        try:
            proc=subprocess.run(command,cwd=self.root,capture_output=True,text=True,timeout=240,check=False)
            out.mkdir(parents=True,exist_ok=True)
            (out/"console.txt").write_text((proc.stdout+"\n"+proc.stderr)[-16000:],encoding="utf-8")
            if kind=="unit":
                match=re.search(r"Ran (\d+) tests?",proc.stderr+"\n"+proc.stdout)
                total=int(match.group(1)) if match else 0
                failure_matches=re.search(r"failures=(\d+)",proc.stderr)
                error_matches=re.search(r"errors=(\d+)",proc.stderr)
                failures=int(failure_matches.group(1)) if failure_matches else 0
                errors=int(error_matches.group(1)) if error_matches else (1 if proc.returncode and not total else 0)
                skipped_match=re.search(r"skipped=(\d+)",proc.stderr)
                skipped=int(skipped_match.group(1)) if skipped_match else 0
                passed=max(0,total-failures-errors-skipped) if proc.returncode in (0,1) and total else 0
                (out/"unit-report.json").write_text(json.dumps({"synthetic":True,"timestamp":datetime.now(timezone.utc).isoformat(),
                    "summary":{"scheduled":total,"passed":passed,"failed":failures,"errors":errors,
                    "skipped":skipped,"gate":"PASS" if proc.returncode==0 and total and passed==total else "BLOCKED"},"rows":[]},indent=2))
            report_path=out/REPORTS[kind][0]
            (out/"ui-meta.json").write_text(json.dumps({"action":action,"exit_code":proc.returncode}),encoding="utf-8")
            status="complete" if report_path.is_file() and proc.returncode in (0,1) else "error"
            message=f"Run finished (exit {proc.returncode})" if status=="complete" else "Execution error; see console output"
        except (OSError,subprocess.TimeoutExpired) as exc:
            status="error";message=type(exc).__name__
        with self.lock:
            self.active={"id":key,"action":action,"status":status,"message":message}

    def console(self,key):
        entry=self._entries().get(key)
        if entry is None or entry[3]!="Local":return None
        p=entry[0]/"console.txt"
        if p.is_file() and not p.is_symlink():return p.read_text()[-16000:]
        return None

def handler_class(dash):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def _host_ok(self):
            port=self.server.server_address[1]
            return self.headers.get("Host") in (f"127.0.0.1:{port}",f"localhost:{port}")
        def respond(self,status,body,mime="application/json; charset=utf-8"):
            if not isinstance(body,bytes):body=json.dumps(body).encode()
            self.send_response(status);self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            if not self._host_ok():return self.respond(403,{"error":"Loopback host required"})
            parsed=urlparse(self.path)
            static={"/":("index.html","text/html; charset=utf-8"),"/dashboard.css":("dashboard.css","text/css; charset=utf-8"),"/dashboard.js":("dashboard.js","text/javascript; charset=utf-8")}
            if parsed.path in static:
                name,mime=static[parsed.path]
                return self.respond(200,(ROOT/"web"/name).read_bytes(),mime)
            if parsed.path=="/api/state":return self.respond(200,dash.state())
            if parsed.path=="/api/report":
                key=parse_qs(parsed.query).get("id",[""])[0]
                report=dash.report(key)
                return self.respond(200,report) if report else self.respond(404,{"error":"Report not found"})
            if parsed.path=="/api/console":
                key=parse_qs(parsed.query).get("id",[""])[0]
                output=dash.console(key)
                return self.respond(200,{"console":output}) if output is not None else self.respond(404,{"error":"No console output"})
            return self.respond(404,{"error":"Not found"})
        def do_POST(self):
            if not self._host_ok():return self.respond(403,{"error":"Loopback host required"})
            host=self.headers.get("Host")
            if self.headers.get("Origin") not in (None,f"http://{host}") or self.headers.get("X-QA-Token")!=dash.token:
                return self.respond(403,{"error":"Invalid local session"})
            if self.path!="/api/run":return self.respond(404,{"error":"Not found"})
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=512 or self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError()
                payload=json.loads(self.rfile.read(size))
                if not isinstance(payload,dict) or set(payload)!={"action"} or not isinstance(payload["action"],str):raise ValueError()
            except (ValueError,TypeError):return self.respond(400,{"error":"Invalid request"})
            return self.respond(*dash.start(payload["action"]))
    return Handler

def main():
    p=argparse.ArgumentParser(description="Run the local QA dashboard")
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--open",action="store_true",help="Open your browser")
    args=p.parse_args()
    dash=Dashboard()
    with ThreadingHTTPServer(("127.0.0.1",args.port),handler_class(dash)) as server:
        url=f"http://127.0.0.1:{server.server_address[1]}"
        print(f"Agentic QA Lab dashboard: {url}",flush=True)
        if args.open: webbrowser.open(url)
        try:server.serve_forever()
        except KeyboardInterrupt:print("\nDashboard stopped.")
if __name__=="__main__":main()
