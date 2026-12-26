from fastapi import APIRouter, Depends, status, WebSocket, WebSocketDisconnect
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from uuid import UUID
from typing import Optional
from api.schemas.auth import UserOut
from api.schemas.chat import ChatStartResponse, ChatRequest, ChatResponse
from api.dependencies.auth import get_current_user, security
from api.core.security import verify_and_decode_jwt
from api.services.chat_service import ChatService
import asyncio
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/chat", tags=["Chat & Conversations"])

def get_ws_user(token: str) -> Optional[UserOut]:
    """Helper to verify WebSocket access tokens."""
    payload = verify_and_decode_jwt(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    email = payload.get("email")
    role = "manager" if (payload.get("app_metadata") or {}).get("role") == "manager" else "customer"
    if not user_id or not email:
        return None
    return UserOut(id=UUID(user_id), email=email, role=role)

@router.post("/start", response_model=ChatStartResponse, status_code=status.HTTP_201_CREATED)
def start_conversation(
    current_user: UserOut = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Initializes a new conversation session record. Generates a new thread ID in the backend 
    and links it to the active authenticated user profile.
    """
    token = credentials.credentials
    conversation_id = ChatService.start_conversation(current_user.id, token)
    return ChatStartResponse(conversation_id=conversation_id)

@router.post("/message", response_model=ChatResponse)
def post_message(
    request: ChatRequest,
    current_user: UserOut = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Posts a customer message to a conversation thread. Executes the triager workflow,
    registers response history logs, and flags review actions.
    """
    token = credentials.credentials
    return ChatService.post_message(
        user_id=current_user.id,
        conversation_id=request.conversation_id,
        content=request.content,
        jwt_token=token
    )

@router.websocket("/ws/{thread_id}")
async def websocket_chat_endpoint(websocket: WebSocket, thread_id: UUID):
    """Keep access tokens out of request URLs and use the same service as REST."""
    await websocket.accept()
    try:
        auth = await asyncio.wait_for(websocket.receive_json(), timeout=10)
        token = auth.get("token") if isinstance(auth, dict) else None
        user = await run_in_threadpool(get_ws_user, token) if isinstance(token, str) and token else None
        if not user:
            await websocket.close(code=1008, reason="Sign in again")
            return
        await websocket.send_json({"event": "ready"})
        while True:
            data = await websocket.receive_json()
            content = data.get("content") if isinstance(data, dict) else None
            if not isinstance(content, str) or not content.strip():
                await websocket.send_json({"event":"error", "content":"Please enter a message."})
                continue
            await websocket.send_json({"event":"status", "node":"planner_node"})
            try:
                result = await run_in_threadpool(ChatService.post_message, user.id, thread_id, content.strip(), token)
                await websocket.send_json({"event": "interrupt" if result.escalated else "completion",
                                           "content": result.escalation_reason if result.escalated else result.response})
            except HTTPException as exc:
                await websocket.send_json({"event":"error", "content":exc.detail})
            except Exception:
                await websocket.send_json({"event":"error", "content":"We could not process this message. Please reload the chat."})
    except WebSocketDisconnect:
        return
    except (TimeoutError, ValueError):
        await websocket.close(code=1008)
