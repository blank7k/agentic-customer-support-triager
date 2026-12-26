"""Offline integration checks. Run python -m unittest -v from backend/."""
import os
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4
from fastapi import HTTPException
from fastapi.testclient import TestClient
from api.main import app
from api.services.chat_service import ChatService
from api.services.approval_service import ApprovalService
from api.services.graph_service import GraphService
from api.routers.approvals import get_thread_state
import nodes
from guardrails import run_guarded_agent
from approval_policy import needs_refund_approval

class TriagerTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SUPPORT_MODE="legacy"))
        self.thread = str(uuid4())
        self.config = {"configurable": {"thread_id": self.thread}}
        self.llm = self.enterContext(patch("nodes.llm"))
        self.enterContext(patch.object(nodes.retriever, "retrieve_relevant_context", return_value="policy"))
        self.llm.invoke.return_value.content = "Contact test@example.org"
        self.plan("refund")

    def plan(self, *agents):
        self.llm.with_structured_output.return_value.invoke.return_value = nodes.RouterPlan(
            reasons="test", tasks=[nodes.TaskModel(agent=a, instruction=f"{a} for order ORD-{100+i}") for i,a in enumerate(agents)])

    def test_ids(self):
        for query, labels, expected in [
            ("refund for order ORD-123", "order|refund|item", "ORD-123"),
            ("tracking number TRK-123", "tracking|order|shipment", "TRK-123"),
            ("invoice ID: INV-456", "invoice", "INV-456"),
            ("refund my shoes", "order|refund|item", ""),
            ("refund #ABC", "order|refund", "ABC")]:
            with self.subTest(query=query):
                self.assertEqual(nodes.extract_id(query, labels), expected)

    def test_liveness(self):
        self.assertEqual(TestClient(app).get("/health/liveness").json()["status"], "healthy")

    @patch("api.routers.health.get_supabase_admin_client")
    def test_readiness_no_rows(self, client):
        response = TestClient(app).get("/health/readiness")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        client.return_value.table.assert_called_once_with("conversations")
        query = client.return_value.table.return_value
        query.select.assert_called_once_with("id")
        query.select.return_value.limit.assert_called_once_with(0)
        query.select.return_value.limit.return_value.execute.assert_called_once_with()

    @patch("api.routers.health.get_supabase_admin_client")
    def test_readiness_private_failure(self, client):
        client.return_value.table.return_value.select.return_value.limit.return_value.execute.side_effect = RuntimeError("private database error")
        response = TestClient(app).get("/health/readiness")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["status"], "unready")
        self.assertNotIn("private database error", response.text)

    def test_guard(self):
        self.assertEqual(run_guarded_agent("   ", self.config)["status"], "rejected")
        self.llm.invoke.assert_not_called()

    def test_dispatch(self):
        self.plan("billing", "shipping")
        result = run_guarded_agent("Check my order", self.config)
        self.assertEqual([r["agent"] for r in result["results"]], ["billing", "shipping"])
        self.assertEqual(result["final_response"], "Contact [EMAIL]")

    def test_threshold(self):
        for amount in [70, 70.01]:
            self.assertEqual(needs_refund_approval(dict(order_id="ORD-10", refund_amount=amount))[0], amount > 70)

    def test_two_reviews(self):
        self.plan("refund", "refund")
        res = run_guarded_agent("two returns", self.config)
        self.assertEqual(res["status"], "interrupted")
        GraphService.inject_approval_decision(self.thread, "rejected")
        res = run_guarded_agent(None, self.config)
        self.assertEqual(res["status"], "interrupted")
        self.assertEqual(res["results"][0]["status"], "failed")
        GraphService.inject_approval_decision(self.thread, "approved")
        res = run_guarded_agent(None, self.config)
        self.assertEqual([r["status"] for r in res["results"]], ["failed", "completed"])

    def test_missing_state(self):
        with self.assertRaises(HTTPException):
            self.clients("approval_service")
            get_thread_state(self.thread, credentials=Mock(credentials="test"))

    def clients(self, module):
        return [self.enterContext(patch(f"api.services.{module}.get_supabase{suffix}_client")).return_value
                for suffix in ("", "_admin")]

    def test_no_claim_after_restart(self):
        db, admin = self.clients("approval_service")
        with self.assertRaises(HTTPException):
            ApprovalService.submit_decision(uuid4(), self.thread, "approved", "test")
        db.table.return_value.update.assert_not_called()
        admin.table.return_value.insert.assert_not_called()

    def test_reason(self):
        self.clients("chat_service")
        reply = ChatService.post_message(uuid4(), uuid4(), "refund", "test")
        self.assertIn("75", reply.escalation_reason)

    def test_model_failure(self):
        self.clients("chat_service")
        self.llm.with_structured_output.return_value.invoke.side_effect = RuntimeError("offline")
        with self.assertRaises(HTTPException):
            ChatService.post_message(uuid4(), uuid4(), "refund", "test")

    def test_resume_failure(self):
        db, admin = self.clients("approval_service")
        run_guarded_agent("refund", self.config)
        self.pending(db)
        self.llm.invoke.side_effect = RuntimeError("offline")
        with self.assertRaises(HTTPException) as err:
            ApprovalService.submit_decision(uuid4(), self.thread, "approved", "test")
        self.assertEqual(err.exception.status_code, 502)
        admin.rpc.assert_not_called()

    def pending(self, db):
        import json
        state = GraphService.get_thread_state(self.thread).values
        query = db.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value
        query.execute.return_value.data = [{"id":str(uuid4()), "snapshot":json.loads(json.dumps(state))}]
        from graph import app as workflow
        workflow.checkpointer.delete_thread(self.thread)

    def test_approval_service(self):
        db, admin = self.clients("approval_service")
        run_guarded_agent("refund", self.config)
        self.pending(db)
        result = ApprovalService.submit_decision(uuid4(), self.thread, "approved", "test")
        self.assertEqual(result["final_response"], "Contact [EMAIL]")
        self.assertEqual(admin.rpc.call_args.args[0], "finish_review")

    def test_websocket(self):
        self.plan("shipping")
        self.clients("chat_service")
        with patch("api.routers.chat.get_ws_user", return_value=Mock()), TestClient(app).websocket_connect(
                f"/api/v1/chat/ws/{self.thread}") as ws:
            ws.send_json({"token":"test"})
            self.assertEqual(ws.receive_json()["event"], "ready")
            ws.send_json({"content": "track my order"})
            self.assertEqual(ws.receive_json()["event"], "status")
            self.assertEqual(ws.receive_json(), {"event": "completion", "content": "Contact [EMAIL]"})

    def test_unowned_thread(self):
        db, admin = self.clients("chat_service")
        db.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value.data = []
        with self.assertRaises(HTTPException) as exc:
            ChatService.post_message(uuid4(), uuid4(), "refund", "test")
        self.assertEqual(exc.exception.status_code, 404)
        admin.rpc.assert_not_called()
        self.llm.invoke.assert_not_called()

    def test_unconfigured_local_auth(self):
        from api.core.security import verify_and_decode_jwt
        with patch("api.core.security.settings.JWT_SECRET_KEY", ""),              patch("api.core.security.jwt.decode") as local,              patch("api.core.security.get_supabase_client") as remote:
            remote.return_value.auth.get_user.return_value = None
            self.assertIsNone(verify_and_decode_jwt("test"))
            local.assert_not_called()
            remote.return_value.auth.get_user.assert_called_once()
