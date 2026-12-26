"""Persist only the order and conversational routing cues for the demo store."""
from orders import ORDERS


def project_context(state):
    if not isinstance(state, dict):
        state = {}
    order = state.get("order_number")
    topic = state.get("last_topic")
    awaiting = state.get("awaiting_order")
    if not isinstance(order, str) or order not in ORDERS:
        order = ""
    if topic not in ("shipping", "billing", "policy", "refund", "refund_request"):
        topic = ""
    if order or not isinstance(awaiting, list):
        awaiting = []
    # Require explicit consent again if the customer only supplies an ID later.
    if topic == "refund_request" and not order:
        topic = "policy"
    return {"order_number": order, "last_topic": topic,
            "awaiting_order": [k for k in ("shipping", "billing", "refund") if k in awaiting]}


def read_context(client, thread):
    # Use the customer's RLS-scoped client, never customer-authored metadata.
    rows = (client.table("messages").select("support_context")
            .eq("conversation_id", thread).eq("sender", "agent")
            .order("created_at", desc=True).limit(1).execute().data)
    return project_context(rows[0].get("support_context") if rows else None)
