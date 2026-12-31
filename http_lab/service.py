"""In-memory fixtures backed by SQLite. No production integration or network exposure."""
import json, sqlite3, threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

class Store:
    def __init__(self, mutation="none"):
        self.db=sqlite3.connect(":memory:",check_same_thread=False)
        self.lock=threading.RLock()
        self.mutation=mutation
        self.db.executescript("""CREATE TABLE orders(id TEXT PRIMARY KEY, owner TEXT, status TEXT);
          CREATE TABLE events(id INTEGER PRIMARY KEY, order_id TEXT, action TEXT);
          INSERT INTO orders VALUES ('A-100','alpha','processing'), ('A-200','alpha','shipped'), ('B-100','beta','processing');""")
    def snapshot(self):
        with self.lock:
            return {"orders":dict(self.db.execute("SELECT id,status FROM orders").fetchall()),
                    "events":self.db.execute("SELECT order_id,action FROM events ORDER BY id").fetchall()}
    def close(self):
        self.db.close()
    def action(self, method, oid, who, fault):
        with self.lock:
            rec=self.db.execute("SELECT owner,status FROM orders WHERE id=?",(oid,)).fetchone()
            if who not in ("alpha","beta"): return 401,{"code":"UNAUTHENTICATED"}
            if not rec: return 404,{"code":"NOT_FOUND"}
            owner,status=rec
            if owner!=who:
                if self.mutation in ("cross_tenant","all"):
                    return 200,{"code":"OK","status":status,"order_id":oid}
                return 403,{"code":"FORBIDDEN"}
            if method=="GET": return 200,{"code":"OK","status":status,"order_id":oid}
            if status=="shipped":
                if self.mutation in ("silent_write","all"):
                    self.db.execute("UPDATE orders SET status='cancelled' WHERE id=?",(oid,))
                    self.db.commit()
                return 409,{"code":"ALREADY_SHIPPED"}
            if status=="cancelled":
                if self.mutation in ("duplicate_event","all"):
                    self.db.execute("INSERT INTO events(order_id,action) VALUES (?,?)",(oid,"cancel")); self.db.commit()
                return 200,{"code":"ALREADY_CANCELLED","status":status,"order_id":oid}
            if fault:
                if self.mutation in ("false_success","all"):
                    return 200,{"code":"CANCELLED","status":"cancelled","order_id":oid}
                return 503,{"code":"SERVICE_UNAVAILABLE"}
            self.db.execute("UPDATE orders SET status='cancelled' WHERE id=?",(oid,))
            self.db.execute("INSERT INTO events(order_id,action) VALUES (?,?)",(oid,"cancel"))
            self.db.commit()
            return 200,{"code":"CANCELLED","status":"cancelled","order_id":oid}

def make_handler(store):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def reply(self,status,payload):
            raw=json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        def dispatch(self, method):
            path=urlparse(self.path).path.strip("/").split("/")
            if method=="GET" and path==["health"]:
                return self.reply(200,{"code":"HEALTHY"})
            if method not in ("GET","POST"): return self.reply(405,{"code":"METHOD_NOT_ALLOWED"})
            if (method=="GET" and (len(path)!=2 or path[0]!="orders")) or (method=="POST" and (len(path)!=3 or path[0]!="orders" or path[2]!="cancel")):
                return self.reply(404,{"code":"ROUTE_NOT_FOUND"})
            if method=="POST":
                if self.headers.get("Content-Type","").split(";")[0]!="application/json":
                    return self.reply(415,{"code":"UNSUPPORTED_MEDIA_TYPE"})
                try:
                    size=int(self.headers.get("Content-Length","0"))
                    if size<1 or size>1024: raise ValueError()
                    payload=json.loads(self.rfile.read(size))
                    if payload != {}: raise ValueError()
                except (ValueError,TypeError,json.JSONDecodeError):
                    return self.reply(400,{"code":"INVALID_REQUEST"})
            token=self.headers.get("Authorization","")
            who={"Bearer demo-alpha":"alpha","Bearer demo-beta":"beta"}.get(token)
            self.reply(*store.action(method,path[1],who,self.headers.get("X-Demo-Fault")=="temporary"))
        def do_GET(self): self.dispatch("GET")
        def do_POST(self): self.dispatch("POST")
        def do_DELETE(self): self.dispatch("DELETE")
    return Handler

@contextmanager
def server(mutation="none"):
    store=Store(mutation)
    httpd=ThreadingHTTPServer(("127.0.0.1",0),make_handler(store))
    thread=threading.Thread(target=httpd.serve_forever,kwargs={"poll_interval":0.01},daemon=True)
    thread.start()
    try: yield httpd.server_address[1],store
    finally:
        httpd.shutdown();thread.join(5);httpd.server_close();store.close()
