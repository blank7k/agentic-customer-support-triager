import os
from orders import lookup, resolve, ORDERS
from conversation import refine
from state import AgentType

def enabled():
    return os.getenv("SUPPORT_MODE", "store") == "store"

def plan(state):
    text = state["customer_request"]
    order, kinds, reply = lookup(text, state.get("order_number", ""), state.get("awaiting_order", []))
    order, kinds, reply, topic, acknowledgement, draft = refine(state, order, kinds, reply)
    tasks = [{"id": f"task_{i}", "agent": AgentType(kind), "status": "pending",
              "instruction": f"Check {kind} for order {order}"} for i, kind in enumerate(kinds)] if not reply else []
    return {"review_messages": {}, "tasks": tasks, "current_task_index": 0, "results": [], "order_number": order,
            "last_topic": topic, "acknowledgement": acknowledgement,
            "awaiting_order": kinds if not order else [], "store_reply": reply, "grounded_draft": draft,
            "approval_required": False, "approval_status": "pending", "approval_reason": None, "final_response": ""}

def work(state):
    idx = state["current_task_index"]
    tasks = [dict(task) for task in state["tasks"]]
    task = tasks[idx]
    answer, review = resolve(state["order_number"], task["agent"].value)
    task["status"] = "pending" if review else "completed"
    result = {"agent": task["agent"], "task_id": task["id"], "status": task["status"],
              "summary": answer, "detail": answer}
    messages = state.get("review_messages", {})
    if review:
        messages = {k: ORDERS[state["order_number"]][k] for k in ("approved", "declined")}
    return {"review_messages": messages, "tasks": tasks, "current_task_index": idx + 1,
            "results": [*state["results"], result], "approval_required": review,
            "approval_reason": answer if review else None}

def summarize(state):
    answers = []
    for result in state["results"]:
        if result["agent"] == AgentType.REFUND and state["approval_status"] in {"approved", "rejected"}:
            key = "approved" if state["approval_status"] == "approved" else "declined"
            answers.append(state.get("review_messages", {}).get(key) or ORDERS[state["order_number"]][key])
        else:
            answers.append(result["detail"])
    body = state.get("store_reply") or "\n\n".join(answers)
    if state.get("grounded_draft") and len(answers) == 1 and state["approval_status"] == "pending":
        body = state["grounded_draft"]
    prefix = state.get("acknowledgement", "") if state.get("approval_status") == "pending" else ""
    return {"final_response": prefix + body}
