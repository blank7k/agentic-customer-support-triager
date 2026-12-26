import os
from uuid import UUID
from store_context import read_context, project_context
from fastapi import HTTPException
from guardrails import InputGuardrail
from api.database.client import get_supabase_client, get_supabase_admin_client
from api.services.graph_service import GraphService
from api.schemas.chat import ChatResponse

class ChatService:
    @staticmethod
    def start_conversation(user_id: UUID, jwt_token: str) -> UUID:
        """
        Creates a new conversation record in the PostgreSQL database under the user's RLS session.
        Returns the backend-generated conversation UUID ID.
        """
        supabase = get_supabase_client(jwt_token)
        response = supabase.table("conversations").insert({
            "user_id": str(user_id),
            "status": "active"
        }).execute()
        
        if not response.data:
            raise Exception("Failed to initialize conversation session in DB")
            
        return UUID(response.data[0]["id"])

    @staticmethod
    def post_message(user_id: UUID, conversation_id: UUID, content: str, jwt_token: str) -> ChatResponse:
        """
        Saves a customer message, executes the LangGraph workflow via GraphService,
        and saves the agent's resolution response.
        """
        supabase = get_supabase_client(jwt_token)
        admin_supabase = get_supabase_admin_client() # System client for updating statuses bypassing client limits
        
        checked = InputGuardrail().validate(content)
        if not checked.is_safe:
            raise HTTPException(422, "Please send a short support question without system instructions.")
        content = checked.processed_text
        thread = str(conversation_id)
        owned = supabase.table("conversations").select("status").eq(
            "id", thread).eq("user_id", str(user_id)).execute().data
        if not owned:
            raise HTTPException(404, "Conversation not found.")
        if owned[0]["status"] == "pending_approval":
            raise HTTPException(409, "This return is already waiting for review.")
        durable = (os.getenv("SUPPORT_CONTEXT") == "postgres"
                   and os.getenv("SUPPORT_MODE", "store") == "store")
        # Ownership and the pending-review lock have already been checked.
        context = read_context(supabase, thread) if durable else None
        supabase.table("messages").insert({
            "conversation_id": thread, "sender": "customer", "content": content
        }).execute()

        # 2. Invoke Graph execution
        if durable:
            res = GraphService.run_workflow(thread, content, store_context=context)
        else:
            res = GraphService.run_workflow(thread, content)
        
        # 3. Check for interrupts (HITL Manager reviews)
        if res.get("status") == "interrupted":
            reason = res.get("approval_reason") or "Policy threshold exceeded"
            
            snapshot = GraphService.get_thread_state(thread).values
            admin_supabase.rpc("queue_review", {
                "p_thread": thread, "p_reason": reason, "p_snapshot": snapshot
            }).execute()

            return ChatResponse(
                status="pending_approval",
                response=None,
                escalated=True,
                escalation_reason=reason
            )
            
        if res.get("status") == "error":
            raise HTTPException(502, "Support workflow failed. Please retry.")
        if res.get("status") == "rejected":
            raise HTTPException(422, res["final_response"])

        # 4. Completed: Save agent response to database
        final_text = res.get("final_response", "")
        extra = {}
        if durable:
            extra["support_context"] = project_context(GraphService.get_thread_state(thread).values)
        # Commit the reply and its context together in one row.
        admin_supabase.table("messages").insert({
            **extra,
            "conversation_id": str(conversation_id),
            "sender": "agent",
            "content": final_text
        }).execute()
        
        return ChatResponse(
            status="completed",
            response=final_text,
            escalated=False
        )
