from uuid import UUID
from state import AgentType
from uuid import uuid4
from typing import List, Dict, Any
from fastapi import HTTPException
from api.database.client import get_supabase_client, get_supabase_admin_client
from api.services.graph_service import GraphService

class ApprovalService:
    @staticmethod
    def list_pending_approvals(jwt_token: str) -> List[Dict[str, Any]]:
        """
        Lists all pending human-in-the-loop approvals for support managers.
        Restricted to managers via database RLS.
        """
        supabase = get_supabase_client(jwt_token)
        response = (supabase.table("approvals")
                    .select("id,conversation_id,escalated_by,reason,status,created_at")
                    .eq("status", "pending").order("created_at").execute())
        return response.data or []

    @staticmethod
    def pending(thread_id, jwt_token):
        rows = get_supabase_client(jwt_token).table("approvals").select("id,snapshot").eq(
            "conversation_id", str(thread_id)).eq("status", "pending").limit(1).execute().data
        if not rows or not isinstance(rows[0].get("snapshot"), dict) or not rows[0]["snapshot"].get("approval_required"):
            raise HTTPException(409, "No saved review for this conversation.")
        return rows[0]

    @staticmethod
    def submit_decision(manager_id: UUID, thread_id: Any, decision: str, jwt_token: str, approval_id=None) -> Dict[str, Any]:
        row = ApprovalService.pending(thread_id, jwt_token)
        if approval_id is not None and str(approval_id) != str(row["id"]):
            raise HTTPException(409, "Review changed. Refresh the queue.")
        # Replay a saved pause in an isolated thread. Failed attempts leave the database untouched.
        from graph import app
        snapshot = row["snapshot"]
        for item in snapshot["tasks"] + snapshot["results"]:
            item["agent"] = AgentType(item["agent"])
        resume_id = str(uuid4())
        config = {"configurable": {"thread_id": resume_id}}
        try:
            app.update_state(config, {**snapshot, "approval_status": decision}, as_node="refund_node")
            result = GraphService.run_workflow(resume_id, None)
        finally:
            app.checkpointer.delete_thread(resume_id)
        if result.get("status") != "completed" or not result.get("final_response"):
            raise HTTPException(502, "Could not finish the review. The request remains pending.")
        reply = result["final_response"]
        get_supabase_admin_client().rpc("finish_review", {
            "p_approval": str(row["id"]), "p_manager": str(manager_id),
            "p_decision": decision, "p_reply": reply
        }).execute()
        app.checkpointer.delete_thread(str(thread_id))
        return {"status": "completed", "final_response": reply}
