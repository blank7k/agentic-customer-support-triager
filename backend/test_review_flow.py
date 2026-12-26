"""Exercise FastAPI, WebSockets and graph replay. No real identities or database writes."""
import os
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
import unittest
import json
from uuid import uuid4
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from api.main import app
from graph import app as workflow


class ReviewFlow(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SUPPORT_MODE="store", SUPPORT_MODEL=""))
        self.client = self.enterContext(TestClient(app))
        self.thread = str(uuid4())
        self.addCleanup(workflow.checkpointer.delete_thread, self.thread)
        self.people = {role: dict(sub=str(uuid4()), email=role+"@example.org",
                                  app_metadata={"role": role}) for role in ("manager","customer")}
        self.customer = {"Authorization":"Bearer customer"}
        self.manager = {"Authorization":"Bearer manager"}
        for module in ("api.dependencies.auth", "api.routers.chat"):
            self.enterContext(patch(module+".verify_and_decode_jwt", side_effect=self.people.get))
        self.db = MagicMock()
        self.admin = MagicMock()
        for module in ("api.services.chat_service", "api.services.approval_service"):
            self.enterContext(patch(module+".get_supabase_client", return_value=self.db))
            self.enterContext(patch(module+".get_supabase_admin_client", return_value=self.admin))
        self.rows = self.db.table.return_value
        self.rows.insert.return_value.execute.return_value.data = [{"id":self.thread}]
        self.owned = self.rows.select.return_value.eq.return_value.eq.return_value
        self.owned.execute.return_value.data = [{"status":"active"}]
        self.path = "/api/v1/approvals/"+self.thread

    def queue(self):
        r = self.client.post("/api/v1/chat/start", headers=self.customer)
        self.assertEqual(r.json()["conversation_id"], self.thread)
        with self.client.websocket_connect("/api/v1/chat/ws/"+self.thread) as ws:
            ws.send_json({"token":"customer"})
            self.assertEqual(ws.receive_json()["event"], "ready")
            ws.send_json({"content":"Please refund 1047"})
            self.assertEqual(ws.receive_json()["event"], "status")
            self.assertEqual(ws.receive_json()["event"], "interrupt")
        name, params = self.admin.rpc.call_args.args
        self.assertEqual(name, "queue_review")
        self.assertEqual(params["p_thread"], self.thread)
        self.owned.execute.return_value.data = [{"status":"pending_approval"}]
        saved = {"id":str(uuid4()), "conversation_id":self.thread, "status":"pending",
                 "escalated_by":"refund","created_at":"2026-12-24T10:00:00Z",
                 "reason":params["p_reason"], "snapshot":json.loads(json.dumps(params["p_snapshot"]))}
        workflow.checkpointer.delete_thread(self.thread)
        self.owned.limit.return_value.execute.return_value.data = [saved]
        self.rows.select.return_value.eq.return_value.order.return_value.execute.return_value.data = [saved]
        return saved["id"]

    def test_customer_cannot_review(self):
        self.assertEqual(self.client.get("/api/v1/approvals/pending",headers=self.customer).status_code,403)
        self.assertEqual(self.client.get(self.path+"/state",headers=self.customer).status_code,403)
        self.assertEqual(self.client.post(self.path+"/decide",headers=self.customer,
            json={"decision":"approved","approval_id":str(uuid4())}).status_code,403)
        self.admin.rpc.assert_not_called()

    def test_stale_case_and_repeat_request(self):
        self.queue()
        old = str(uuid4())
        self.assertEqual(self.client.get(self.path+"/state",params={"approval_id":old},headers=self.manager).status_code,409)
        self.assertEqual(self.client.post(self.path+"/decide",headers=self.manager,
            json={"decision":"approved","approval_id":old}).status_code,409)
        self.assertEqual(self.client.post("/api/v1/chat/message",headers=self.customer,
            json={"content":"Please refund 1047","conversation_id":self.thread}).status_code,409)
        self.assertEqual(self.admin.rpc.call_count,1)

    def review(self, decision):
        key = self.queue()
        queue = self.client.get("/api/v1/approvals/pending",headers=self.manager).json()
        self.assertEqual(queue[0]["id"],key)
        self.assertNotIn("snapshot",queue[0])
        state = self.client.get(self.path+"/state",headers=self.manager,params={"approval_id":key}).json()
        self.assertEqual(state["order_number"],"1047")
        self.assertEqual(state["approval_id"],key)
        payload = {"approval_id":key,"decision":decision}
        response = self.client.post(self.path+"/decide",json=payload,headers=self.manager)
        self.assertEqual(response.status_code,200)
        reply = response.json()["final_response"]
        self.assertIn("1047",reply)
        self.assertIn("approved" if decision=="approved" else "declined",reply)
        self.admin.rpc.assert_called_with("finish_review",{"p_approval":key,
            "p_manager":self.people["manager"]["sub"],"p_decision":decision,"p_reply":reply})
        self.owned.limit.return_value.execute.return_value.data = []
        self.assertEqual(self.client.post(self.path+"/decide",json=payload,headers=self.manager).status_code,409)
        self.assertEqual(self.admin.rpc.call_count,2)

    def test_approve(self):
        self.review("approved")

    def test_decline(self):
        self.review("rejected")
