import os
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
import unittest
from unittest.mock import patch
from uuid import uuid4
from guardrails import run_guarded_agent
from orders import ASK, UNKNOWN, APPROVED, DECLINED, MULTI, ORDERS, HELP
from api.services.graph_service import GraphService
from api.dependencies.auth import get_current_user
from fastapi.security import HTTPAuthorizationCredentials

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SUPPORT_MODE="store", SUPPORT_MODEL=""))
        self.thread = str(uuid4())

    def ask(self, text):
        return run_guarded_agent(text, {"configurable": {"thread_id": self.thread}})

    def test_followup(self):
        self.assertEqual(self.ask("Where's my parcel?")["final_response"], ASK)
        self.assertEqual(self.ask("ORD-1042")["final_response"], ORDERS["1042"]["shipping"])
        self.assertEqual(self.ask("What was I charged?")["final_response"], ORDERS["1042"]["billing"])

    def test_unverified_order(self):
        self.ask("Track 1042")
        self.assertEqual(self.ask("refund 9087")["final_response"], UNKNOWN)
        self.assertEqual(self.ask("refund")["final_response"], ASK)

    def test_two_orders(self):
        self.assertEqual(self.ask("track 1042 and refund 1043")["final_response"], MULTI)

    def test_multiple_intents(self):
        result = self.ask("Order 1044, charged twice and I want a return")
        self.assertEqual([r["agent"] for r in result["results"]], ["billing", "refund"])
        self.assertEqual(result["status"], "completed")
        self.assertIn("two settled", result["final_response"])

    def test_approval(self):
        for decision, message in (("approved", APPROVED), ("rejected", DECLINED)):
            self.thread = str(uuid4())
            self.assertEqual(self.ask("1043 is broken, please refund")["status"], "interrupted")
            GraphService.inject_approval_decision(self.thread, decision)
            self.assertEqual(self.ask(None)["final_response"], message)

    def test_status_does_not_request_return(self):
        self.assertEqual(self.ask("Where is my refund for 1043?")["status"], "completed")
        self.assertIn("haven't requested", self.ask("Refund status 1043")["final_response"])

    def test_no_invented_facts(self):
        self.assertEqual(self.ask("hello")["final_response"], HELP)

    def test_role_source(self):
        auth = HTTPAuthorizationCredentials(scheme="Bearer", credentials="dummy")
        payload = {"email":"tester@example.org","sub":str(uuid4()),"user_metadata":{"role":"manager"}}
        with patch("api.dependencies.auth.verify_and_decode_jwt", return_value=payload):
            self.assertEqual(get_current_user(auth).role, "customer")
            payload["app_metadata"] = {"role":"manager"}
            self.assertEqual(get_current_user(auth).role, "manager")

    def test_payment_followups(self):
        self.ask("I was charged twice on order 1042")
        self.assertIn("temporary hold", self.ask("Pending")["final_response"])
        self.assertIn("reconcile", self.ask("Both settled now")["final_response"])
        self.assertNotIn("reconcile", self.ask("Settled for order 1043")["final_response"])

    def test_policy_does_not_submit(self):
        self.ask("What is the return window?")
        result = self.ask("1043")
        self.assertEqual(result["status"], "completed")
        self.assertIn("haven't started", result["final_response"])
        self.assertEqual(self.ask("I want a return")["status"], "interrupted")

    def test_missing_delivery(self):
        self.ask("Track 1043")
        self.assertIn("proof of delivery", self.ask("It's not there")["final_response"])

    def test_damage_is_not_consent(self):
        self.assertEqual(self.ask("1043 arrived broken")["status"], "completed")
        self.assertEqual(self.ask("I don't want a return")["status"], "completed")

    def test_human_handoff(self):
        reply = self.ask("Can I speak with a real person?")["final_response"]
        self.assertIn("Open a ticket", reply)
        self.assertIn("haven't opened", reply)

    def test_model_path(self):
        import json
        from types import SimpleNamespace
        response = SimpleNamespace(usage={"prompt_tokens":10,"completion_tokens":9},
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({
                "intent":"lookup","topics":["shipping"],"acknowledgement":"I understand how frustrating this is."
            })))])
        with patch.dict(os.environ, SUPPORT_MODEL="groq/test"), patch("litellm.cache", None), patch("litellm.completion",return_value=response) as model:
            result = self.ask("1042 hasn't shown up. Contact me at me@example.org")
            self.assertIn("Mumbai", result["final_response"])
            self.assertIn("frustrating", result["final_response"])
            self.assertNotIn("me@example.org", str(model.call_args))
            self.assertEqual(model.call_args.kwargs["model"], "groq/test")

    def test_model_timeout(self):
        with patch.dict(os.environ, SUPPORT_MODEL="groq/test"), patch("litellm.cache", None), patch("litellm.completion",side_effect=TimeoutError()) as model:
            self.assertIn("Mumbai", self.ask("Track 1042")["final_response"])
            model.assert_called_once()

    def test_model_cannot_create_refund(self):
        from conversation import Interpretation
        suggestion = Interpretation(topics=["refund"], intent="lookup", acknowledgement="Refund sent for $999")
        with patch("conversation.interpret", return_value=suggestion):
            result = self.ask("Something happened to 1043")
            self.assertEqual(result["status"], "completed")
            self.assertNotIn("999", result["final_response"])

    def test_late_delivery(self):
        self.assertIn("sorry", self.ask("Bro, I've been waiting for five days and nobody is responding. Where the hell is my order?")["final_response"])
        self.assertIn("Mumbai", self.ask("1042")["final_response"])
        for text in ("What if it doesn't arrive tomorrow?", "It is past 8 pm and still not here"):
            self.assertIn("shipping ticket for order 1042", self.ask(text)["final_response"])
        self.assertNotIn("backpack", self.ask("Track 1043")["final_response"])

    def test_explicit_damaged_item_refund(self):
        self.ask("Track 1042")
        with patch("conversation.interpret", side_effect=AssertionError("explicit command reached model")):
            result = self.ask("My headphones broke. Please refund order 1043.")
        self.assertEqual(result["status"], "interrupted")
        self.assertIn("$89", result["approval_reason"])

    def test_non_command_return(self):
        for text in ("My headphones broke. Can I return order 1043?",
                     "My headphones broke. Please don't refund order 1043.",
                     "What is the refund status for order 1043?",
                     "Please refund order 1046", "Please refund order 1042"):
            with self.subTest(text=text):
                self.assertEqual(self.ask(text)["status"], "completed")

    def test_refund_question(self):
        for text in ("How do I get a refund for 1043?", "Can I return 1043?", "I do not want a refund for 1043"):
            self.assertEqual(self.ask(text)["status"], "completed")
        self.assertEqual(self.ask("Please refund 1043")["status"], "interrupted")

    def test_split_request(self):
        self.assertIn("Which order", self.ask("I want a refund")["final_response"])
        self.assertEqual(self.ask("1043")["status"], "interrupted")

    def test_split_question(self):
        self.ask("How do I request a refund?")
        self.assertIn("haven't started", self.ask("1043")["final_response"])

    def test_indirect_shipping_request(self):
        with patch("conversation.interpret", side_effect=AssertionError("unnecessary model call")):
            reply = self.ask("I've been waiting five days and nobody has replied. Is my backpack still on the way?")["final_response"]
        self.assertIn("sorry", reply)
        self.assertIn("Which order", reply)
        self.assertIn("Mumbai", self.ask("1042")["final_response"])
        self.assertIn("shipping ticket", self.ask("What if it doesn't arrive tomorrow?")["final_response"])

    def test_shipping_phrases(self):
        for phrase in ("Is it on its way?", "Is it in transit?", "Is it out for delivery?"):
            self.assertIn("Mumbai", self.ask("1042 " + phrase)["final_response"])

    def test_grounded_shipping_in_one_call(self):
        from types import SimpleNamespace
        import json
        draft = "The carrier expects it tomorrow by 8 pm. Your backpack is at the Mumbai sorting hub and weather delayed delivery by a day."
        payload = dict(topics=["shipping"], intent="lookup", acknowledgement="", draft=draft)
        response = SimpleNamespace(usage={"prompt_tokens": 10, "completion_tokens": 9},
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])
        with patch.dict(os.environ, SUPPORT_MODEL="groq/openai/gpt-oss-20b"), patch("litellm.cache", None), patch("litellm.completion", return_value=response) as model:
            answer = self.ask("When should I expect 1042?")["final_response"]
            model.assert_called_once()
            self.assertEqual(model.call_args.kwargs["num_retries"], 0)
            record = json.loads(model.call_args.kwargs["messages"][-1]["content"])["record"]
            self.assertEqual(set(record), {"shipping"})
            self.assertNotIn("headphones", str(record))
            self.assertTrue(answer.startswith(draft), answer)
            self.assertIn("shipping ticket", answer)
            self.assertIn("Weather", self.ask("Why?")["final_response"])
            model.assert_called_once()
        self.assertEqual(self.ask("Track 1043")["final_response"], ORDERS["1043"]["shipping"])

    def test_generated_billing(self):
        from conversation import Interpretation
        ai = Interpretation(topics=["billing"], intent="lookup", acknowledgement="",
                            draft="Our records show two settled $48 payments for one pair of shoes.")
        with patch("conversation.interpret", return_value=ai):
            answer = self.ask("Order 1044, two identical transactions")["final_response"]
        self.assertTrue(answer.startswith(ai.draft))
        self.assertIn("billing ticket", answer)
        self.assertIn("card details", answer)

    def test_reject_untrusted_replies(self):
        from conversation import Interpretation
        for draft in ("I issued your refund.", "I found two settled $98 payments for one pair of shoes.",
                      "Your backpack is at the Mumbai sorting hub.", "Send me your card number.",
                      "I found two settled $48 payments for one pair of shoes. Visit evil.example",
                      "The carrier marked the headphones delivered yesterday at reception."):
            ai = Interpretation(topics=["billing"], intent="lookup", acknowledgement="", draft=draft)
            with patch("conversation.interpret", return_value=ai):
                self.assertEqual(self.ask("Billing 1044")["final_response"], ORDERS["1044"]["billing"])

    def test_no_generated_approval(self):
        from conversation import Interpretation
        ai = Interpretation(topics=["refund"], intent="lookup", acknowledgement="", draft="Already approved.")
        with patch("conversation.interpret", return_value=ai):
            self.assertEqual(self.ask("Please refund 1043")["status"], "interrupted")
            GraphService.inject_approval_decision(self.thread, "rejected")
            self.assertEqual(self.ask(None)["final_response"], DECLINED)

    def test_all_demo_records(self):
        from response_grounding import evidence, grounded_reply
        for order in ORDERS:
            for topic, groups in evidence(order, []).items():
                facts = [group[0] for group in groups]
                self.assertTrue(facts)
                self.assertTrue(grounded_reply(order, topic, ". ".join(facts)))
                self.assertFalse(grounded_reply(order, topic, facts[0] + ". " + facts[0]))
        self.assertEqual(evidence("1043", ["refund"]), {})
        self.assertEqual(evidence("9999", []), {})

    def test_eta_first_without_inference(self):
        with patch("conversation.interpret", side_effect=AssertionError("unnecessary inference")):
            text = "When should I expect my backpack for order 1042? Please give me the arrival estimate first, then explain the delay."
            reply = self.ask(text)["final_response"]
            self.assertTrue(reply.startswith("The carrier expects it tomorrow by 8 pm. Weather"))
            self.assertIn("Mumbai", reply)
            self.assertIn("shipping ticket", reply)

    def test_model_phrase_selection(self):
        from conversation import Interpretation
        ai = Interpretation(topics=["shipping"], intent="lookup", acknowledgement="", draft="3a 2a 1a")
        with patch("conversation.interpret", return_value=ai):
            result = self.ask("Track 1042")["final_response"]
        self.assertTrue(result.startswith("The carrier"))
        self.assertIn("Mumbai", result)
        self.assertIn("shipping ticket", result)

    def test_invalid_model_selections(self):
        from response_grounding import grounded_reply
        for draft in ("1a 1b 2a", "1a 2a 3z", "1a 2a", "1a 2a 3a refund approved"):
            self.assertFalse(grounded_reply("1042", "shipping", draft))

    def test_policy_retrieval_scoped(self):
        from demo_retrieval import retrieve
        self.assertEqual(retrieve("unworn shoes tags", "returns", "1044")[0]["id"], "R4")
        self.assertFalse(retrieve("unworn shoes tags", "returns", "1043"))
        self.assertFalse(retrieve("manager approval", "returns", "9999"))
        self.assertFalse(retrieve("warranty", "returns", "1043"))
        self.assertEqual(retrieve("posted settled", "billing", "1043")[0]["id"], "B2")

    def test_policy_model_receives_retrieved_passages_once(self):
        from types import SimpleNamespace
        import json
        payload = dict(topics=["refund"], intent="return_policy", acknowledgement="", draft="R4 R1")
        response = SimpleNamespace(usage={"prompt_tokens":10,"completion_tokens":9},
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])
        with patch.dict(os.environ, SUPPORT_MODEL="groq/test"), patch("litellm.cache", None), patch("litellm.completion", return_value=response) as model:
            r = self.ask("Can I return the shoes in order 1044? Do I need tags?")
            model.assert_called_once()
            data = json.loads(model.call_args.kwargs["messages"][-1]["content"])
            self.assertEqual(set(data["passages"]), {"R1", "R4"})
            self.assertNotIn("headphones", str(data))
            self.assertEqual(r["status"], "completed")
            answer = r["final_response"]
            self.assertIn("R4 (Shoe condition)", answer)
            self.assertLess(answer.index("unworn"), answer.index("10 days"))

    def test_policy_invented_rule_rejected(self):
        from conversation import Interpretation
        ai = Interpretation(topics=["refund"], intent="return_policy", acknowledgement="", draft="R9 approved for 90 days")
        with patch("conversation.interpret", return_value=ai):
            r = self.ask("Can I return order 1043?")
        self.assertEqual(r["status"], "completed")
        answer = r["final_response"]
        self.assertIn("R2 (Manager review)", answer)
        self.assertNotIn("90 days", answer)
        self.assertNotIn("R9", answer)
        self.assertIn("haven't started", answer)

    def test_policy_change_order(self):
        self.assertIn("R4", self.ask("Return policy for 1044")["final_response"])
        answer = self.ask("What about 1043?")["final_response"]
        self.assertIn("R2", answer)
        self.assertNotIn("shoes", answer)
        self.assertIn("R3", self.ask("Can I return 1042 before delivery?")["final_response"])

    def test_no_policy_guess(self):
        answer = self.ask("What is the restocking fee for order 1043?")["final_response"]
        self.assertIn("couldn't verify", answer)
        with patch("demo_retrieval.load_index", return_value=({}, {})):
            self.assertIn("couldn't verify", self.ask("Can I return 1043?")["final_response"])

    def test_shipping_and_billing_sources(self):
        self.ask("Track 1042")
        self.assertIn("S1 (", self.ask("What if it doesn't arrive tomorrow?")["final_response"])
        self.ask("Track 1043")
        self.assertIn("S2 (", self.ask("It's not there")["final_response"])
        self.ask("Charged twice 1043")
        self.assertIn("B1 (", self.ask("Pending")["final_response"])
        self.assertIn("B2 (", self.ask("Both posted")["final_response"])
        self.ask("Charged twice 1044")
        self.assertIn("B3 (", self.ask("What next?")["final_response"])

    def test_policy_question_no_consent(self):
        self.assertEqual(self.ask("Return deadline for order 1043")["status"], "completed")
        self.assertEqual(self.ask("Please refund 1043")["status"], "interrupted")

    def test_incomplete_policy_fails_closed(self):
        from demo_retrieval import load_index
        docs, df = load_index()
        filtered = {k:v for k,v in docs.items() if k != "R2"}
        with patch("demo_retrieval.load_index", return_value=(filtered, df)):
            self.assertIn("couldn't verify", self.ask("Is 1043 eligible for a return?")["final_response"])

    def test_zero_model_simple_policy(self):
        with patch("conversation.interpret", side_effect=AssertionError("unexpected model call")):
            self.assertIn("10 days", self.ask("What is your return policy?")["final_response"])
            self.assertIn("R4", self.ask("1044")["final_response"])

    def test_catalog_review_boundary(self):
        self.assertEqual(self.ask("Please refund 1045")["status"], "completed")
        result = self.ask("Please refund 1050")
        self.assertEqual(result["status"], "interrupted")
        self.assertIn("$70.01", result["approval_reason"])
        self.assertIn("last day", result["approval_reason"])

    def test_catalog_closed_and_in_transit(self):
        for order, reason in [("1046", "closed"), ("1048", "Wait for delivery")]:
            result = self.ask("Please refund " + order)
            self.assertEqual(result["status"], "completed")
            self.assertIn(reason, result["final_response"])
            self.assertNotIn("manager approval", result["final_response"])
        self.assertIn("R3", self.ask("Can I return 1048?")["final_response"])

    def test_catalog_shipping_context(self):
        self.assertIn("Pune", self.ask("Track 1048")["final_response"])
        reply = self.ask("What if it doesn't arrive?")["final_response"]
        self.assertIn("Friday by 6 pm", reply)
        self.assertIn("shipping ticket for order 1048", reply)
        self.assertNotIn("backpack", reply)
        self.assertIn("missed connection", self.ask("Why?")["final_response"])

    def test_catalog_payments(self):
        self.assertIn("two settled $29.50", self.ask("Charged twice for 1049")["final_response"])
        self.assertIn("1049", self.ask("What next?")["final_response"])
        answer = self.ask("Payment for 1051")["final_response"]
        self.assertIn("pending", answer)
        self.assertNotIn("two settled", answer)
        self.assertIn("B1", self.ask("Pending")["final_response"])

    def test_catalog_review_replay(self):
        from api.services.approval_service import ApprovalService
        from graph import app
        import json
        for decision in ("approved", "rejected"):
            self.thread = str(uuid4())
            self.assertEqual(self.ask("Please refund order 1047")["status"], "interrupted")
            saved = json.loads(json.dumps(GraphService.get_thread_state(self.thread).values))
            app.checkpointer.delete_thread(self.thread)
            with patch.object(ApprovalService, "pending", return_value={"id":"test", "snapshot":saved}), \
                 patch("api.services.approval_service.get_supabase_admin_client") as admin, \
                 patch.dict(ORDERS["1047"], approved="wrong current price"):
                reply = ApprovalService.submit_decision(uuid4(), self.thread, decision, "dummy")["final_response"]
                self.assertIn("1047", reply)
                self.assertNotIn("1043", reply)
                if decision == "approved":
                    self.assertIn("$129.50", reply)
                else:
                    self.assertIn("declined", reply)
                admin.return_value.rpc.assert_called_once()
                self.assertEqual(admin.return_value.rpc.call_args.args[1]["p_reply"], reply)
