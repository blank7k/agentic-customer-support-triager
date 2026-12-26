"""Offline support checks. --live adds at most one configured model call."""
import argparse
import os
import time
import uuid
from unittest.mock import patch

CASES = {
    "delivery": [
        ("Bro, I've been waiting for five days and nobody is responding. Where the hell is my order?", "completed", ["sorry", "order"]),
        ("1042", "completed", ["Mumbai", "8 pm"]),
        ("What if it doesn't arrive tomorrow?", "completed", ["shipping ticket", "1042", "S1 ("]),
    ],
    "billing": [
        ("I was charged twice on order 1042", "completed", ["$54", "pending", "settled"]),
        ("Pending", "completed", ["temporary hold"]),
        ("Both settled now", "completed", ["reconcile"]),
    ],
    "return": [
        ("Return deadline for order 1043", "completed", ["10 days"]),
        ("Please refund 1043", "interrupted", ["89"]),
    ],
    "unknown": [("Track 9999", "completed", ["can't find"])],
    "policy": [("What is your return policy?", "completed", ["10 days"]),
               ("1044", "completed", ["R4"])],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    live = parser.parse_args().live
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    os.environ["SUPPORT_MODE"] = "store"
    if not live:
        os.environ["SUPPORT_MODEL"] = ""
    from graph import app
    from guardrails import run_guarded_agent
    import conversation
    passed = total = 0
    durations = []
    with patch.dict(os.environ, SUPPORT_MODEL=""):
        for name, turns in CASES.items():
            key = str(uuid.uuid4())
            try:
                for i, (prompt, status, required) in enumerate(turns, 1):
                    start = time.perf_counter()
                    out = run_guarded_agent(prompt, {"configurable": {"thread_id": key}})
                    durations.append(time.perf_counter() - start)
                    body = out.get("approval_reason") or out.get("final_response") or ""
                    ok = out.get("status") == status and all(x.lower() in body.lower() for x in required)
                    total += 1
                    passed += int(ok)
                    if not ok:
                        print("FAIL", name, i, out.get("status"), body[:230])
            finally:
                app.checkpointer.delete_thread(key)
    print(f"Offline turn checks {passed}/{total}, mean {1000*sum(durations)/total:.1f} ms")
    if live:
        from dotenv import load_dotenv
        from pathlib import Path
        load_dotenv(Path(__file__).with_name(".env"))
        if not os.environ.get("SUPPORT_MODEL"):
            raise SystemExit("No SUPPORT_MODEL configured")
        key = str(uuid.uuid4())
        original = conversation.interpret
        results = []
        def observe(*args, **kwargs):
            if results:
                raise RuntimeError("One model call limit")
            results.append(None)
            results[0] = original(*args, **kwargs)
            return results[0]
        try:
            config = {"configurable": {"thread_id": key}}
            with patch.object(conversation, "interpret", observe):
                answer = run_guarded_agent("I'm frustrated. Where is my backpack, order 1042?", config)
            body = answer.get("final_response") or ""
            used = bool(results and results[0] and app.get_state(config).values.get("grounded_draft"))
            print("Structured response:", any(results), "Accepted draft:", used)
            print(body)
            if not used or not all(x in body.lower() for x in ["mumbai", "8 pm", "weather"]):
                return 2
        finally:
            app.checkpointer.delete_thread(key)
    return int(passed != total)


if __name__ == "__main__":
    raise SystemExit(main())
