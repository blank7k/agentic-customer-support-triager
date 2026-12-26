import json
import os
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from graph import app
from api.services.chat_service import ChatService
from store_context import project_context


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SUPPORT_CONTEXT="postgres", SUPPORT_MODE="store", SUPPORT_MODEL=""))
        self.thread = uuid4()
        self.user = uuid4()
        self.addCleanup(app.checkpointer.delete_thread, str(self.thread))
        client = self.enterContext(patch("api.services.chat_service.get_supabase_client")).return_value
        self.admin = self.enterContext(patch("api.services.chat_service.get_supabase_admin_client")).return_value
        self.messages = MagicMock()
        conversations = MagicMock()
        client.table.side_effect = {"messages":self.messages,"conversations":conversations}.__getitem__
        conversations.select.return_value.eq.return_value.eq.return_value.execute.return_value.data = [{"status":"active"}]
        self.history = self.messages.select.return_value.eq.return_value.eq.return_value.order.return_value.limit.return_value
        self.history.execute.return_value.data = []

    def restart_after(self, text):
        ChatService.post_message(self.user, self.thread, text, "test")
        row = self.admin.table.return_value.insert.call_args.args[0]
        self.history.execute.return_value.data = [json.loads(json.dumps(row))]
        app.checkpointer.delete_thread(str(self.thread))

    def test_restart(self):
        self.restart_after("Where is my order?")
        self.restart_after("1042")
        self.assertIn("1042", ChatService.post_message(self.user,self.thread,"What if it doesn't arrive tomorrow?", "test").response)
        self.messages.select.return_value.eq.assert_called_with("conversation_id",str(self.thread))
        self.messages.select.return_value.eq.return_value.eq.assert_called_with("sender","agent")

    def test_context_cannot_set_approval(self):
        self.assertEqual(project_context({"approval_status":"approved","order_number":"9999","tasks":[1]}),
                         {"order_number":"","last_topic":"","awaiting_order":[]})

    def test_reset_after_review(self):
        self.restart_after("Track 1042")
        self.history.execute.return_value.data = [{"support_context":None}]
        self.assertNotIn("Mumbai",ChatService.post_message(self.user,self.thread,"Where is my order?", "test").response)

    def test_no_implicit_refund(self):
        self.restart_after("Please refund my order")
        result = ChatService.post_message(self.user,self.thread,"1043","test")
        self.assertFalse(result.escalated)
        self.admin.rpc.assert_not_called()
