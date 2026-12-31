import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from dashboard import Dashboard, handler_class, summarize

class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.dash=Dashboard()
        self.server=ThreadingHTTPServer(("127.0.0.1",0),handler_class(self.dash))
        self.thread=threading.Thread(target=self.server.serve_forever,kwargs={"poll_interval":0.01},daemon=True)
        self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.thread.join(5);self.server.server_close()
    def request(self,method,path,body=None,headers=None):
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=4)
        try:
            conn.request(method,path,body=body,headers=headers or {})
            response=conn.getresponse()
            return response.status,response.read()
        finally:conn.close()
    def test_home_and_archived_report(self):
        status,data=self.request("GET","/")
        self.assertEqual(status,200);self.assertIn(b"Agentic QA Lab",data)
        status,data=self.request("GET","/api/report?id=evidence/llm")
        self.assertEqual(status,200)
        result=json.loads(data);self.assertEqual(result["summary"]["total"],24)
        self.assertEqual(result["summary"]["failed"],14)
    def test_path_traversal_rejected(self):
        self.assertEqual(self.request("GET","/api/report?id=../../etc/passwd")[0],404)
        self.assertEqual(self.request("GET","/../../README.md")[0],404)
    def test_host_and_cross_origin(self):
        self.assertEqual(self.request("GET","/api/state",headers={"Host":"not-local.example"})[0],403)
        self.assertEqual(self.request("POST","/api/run",json.dumps({"action":"guard"}),headers={"Origin":"https://not-local.example","Content-Type":"application/json","X-QA-Token":self.dash.token})[0],403)
    def test_token_and_action_allowlist(self):
        self.assertEqual(self.request("POST","/api/run",json.dumps({"action":"guard"}),headers={"Content-Type":"application/json"})[0],403)
        self.assertEqual(self.request("POST","/api/run",json.dumps({"action":"unknown"}),headers={"Content-Type":"application/json","X-QA-Token":self.dash.token})[0],400)
    def test_metric_normalization(self):
        self.assertEqual(summarize("guard",{"summary":{"scheduled":12,"passed":12}})["gate"],"PASS")
        self.assertEqual(summarize("llm",{"summary":{"scheduled":24,"counts":{"PASS":10,"FAIL":14,"ERROR":0},"gate":"BLOCKED"}})["failed"],14)
