"""Chat API Routes

Handles AI chatbot interactions, streaming responses, and session management.
"""

import json
import logging
from datetime import datetime
from typing import List, Optional, AsyncGenerator, Literal
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Request,
)

from pydantic import BaseModel, Field
from sse_starlette import EventSourceResponse
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.database import get_db
from ..core.limiter import limiter, RATE_LIMITED
from ..core.exceptions import UNAUTHORIZED, NOT_FOUND
from ..core.dependencies import (
    get_current_active_user,
    get_current_tenant,
    get_client_ip
)
from ..core.exceptions import (
    ValidationError,
    RateLimitError,
    NotFoundError
)
from ..models.user import User
from ..models.tenant import Tenant

logger = logging.getLogger(__name__)
from ..schemas.chat import ChatRequest as ChatRequestSchema
from ..services.chat_service import ChatService
from ..services.study_chat import StudyInput, StudyState, study_reply, intent

router = APIRouter(prefix="/chat", tags=["chat"])

# Request/Response Models
class ChatRequest(BaseModel):
    """Chat message request"""
    prompt: str = Field(..., min_length=1, max_length=4000, description="User message")
    session_id: Optional[str] = Field(None, description="Chat session ID (optional for new session)")
    metadata: Optional[dict] = Field(default_factory=dict, description="Additional context metadata")
    stream: bool = Field(default=True, description="Enable streaming response")

class ChatResponse(BaseModel):
    """Chat response model"""
    session_id: str
    message_id: int
    response: str
    tokens_used: int
    model_used: Optional[str] = None
    created_at: datetime

class ChatMessage(BaseModel):
    """Chat message model"""
    id: int
    role: str  # user, assistant, system
    content: str
    tokens_used: int
    created_at: datetime

class ChatSession(BaseModel):
    """Chat session model"""
    id: int
    session_uuid: str
    started_at: datetime
    message_count: int
    total_tokens: int

class ChatHistoryResponse(BaseModel):
    """Chat history response"""
    session: ChatSession
    messages: List[ChatMessage]

class SessionListResponse(BaseModel):
    """User chat sessions list"""
    sessions: List[ChatSession]
    total: int

class StreamChunk(BaseModel):
    """Streaming response chunk"""
    session_id: str
    content: str
    finished: bool = False
    tokens_used: Optional[int] = None
    error: Optional[str] = None


def get_chat_service(db: AsyncSession = Depends(get_db)) -> ChatService:
    """Build a ChatService bound to the request's database session."""
    return ChatService(db=db)


class SimpleChatRequest(StudyInput):
    """Simple chat request (no auth required)"""
    prompt: str = Field(..., min_length=1, max_length=4000)
    session_id: Optional[str] = Field(None)

class SimpleChatResponse(BaseModel):
    """Simple chat response"""
    response: str
    session_id: Optional[str] = None
    study_state: Optional[StudyState] = None

class StudyPdfMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=30000)


class StudyPdfRequest(BaseModel):
    messages: List[StudyPdfMessage] = Field(..., min_length=1, max_length=20)


@router.post("/study-pdf", responses=RATE_LIMITED)
@limiter.limit("8/minute;40/hour")
async def download_study_pdf(payload: StudyPdfRequest, request: Request):
    """Export existing AI answers; no provider call, session or database write."""
    if not any(m.role == "assistant" for m in payload.messages):
        raise HTTPException(422, "Generate an answer before downloading it.")
    if sum(len(m.content) for m in payload.messages) > 60000:
        raise HTTPException(422, "Download fewer answers at a time.")
    from app.services.study_pdf import make_study_pdf
    try:
        pdf = await run_in_threadpool(make_study_pdf, [m.model_dump() for m in payload.messages])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="SmartPYQ_Study_Notes.pdf"',
        "Cache-Control": "no-store",
    })


# ---------------- General-purpose doubt-solving chat (stateless) ----------------

class AskRequest(StudyInput):
    """One independent question. No conversation id, no stored history."""
    message: str = Field(..., min_length=1, max_length=4000, description="The user's question")


@router.post("/ask", responses=RATE_LIMITED)
@limiter.limit("10/minute;120/hour")
async def ask_once(payload: AskRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Answer one question with a streaming (SSE) AI response.

    Stateless by design: nothing about this exchange is written to the
    database — no sessions, no message rows, no conversation memory. Each
    request is independent. The system prompt is the general-purpose
    doubt-solver from app.utils.ai; API keys stay server-side.
    """
    from app.utils.ai import ai_service, SMARTPYQ_SYSTEM_PROMPT, AIMessage, chat_answer_options

    tool_result = None
    tool_failed = False
    query = payload.study_query if payload.study_query is not None else payload.message
    if intent(query, payload.study_mode, payload.study_state):
        try:
            tool_result = await study_reply(db, query, payload)
        except Exception:
            logger.warning("Study tool failed in /chat/ask", exc_info=True)
            tool_failed = True

    async def generate() -> AsyncGenerator[str, None]:
        if tool_failed:
            yield json.dumps({"type": "error", "message": "The SmartPYQ study library could not be reached. Please retry."})
            return
        if tool_result is not None:
            yield json.dumps({"type": "content", "content": tool_result.text})
            yield json.dumps({"type": "done", "content": "", "study_state": tool_result.state.model_dump() if tool_result.state else None})
            return
        # NOTE: EventSourceResponse adds the "data: " prefix and CRLF framing
        # itself — yield ONLY the JSON payload here.
        # Greet bare greetings without burning an AI call.
        if len(payload.message) <= 60 and not any(c.isdigit() for c in payload.message):
            lowered = payload.message.lower().strip().rstrip("!?. ")
            if lowered in {"hi", "hello", "hey", "hii", "helo", "good morning", "good evening", "good afternoon"}:
                yield json.dumps({
                    "type": "content",
                    "content": "Hi! Ask me anything — math, code, science, concepts, or anything else you're curious about.",
                })
                yield json.dumps({"type": "done", "content": ""})
                return

        from app.utils.math_answer import exact_arithmetic
        answer = exact_arithmetic(payload.message)
        if answer is not None:
            yield json.dumps({"type": "content", "content": answer})
            yield json.dumps({"type": "done", "content": ""})
            return

        if ai_service.gemini_client is None and ai_service.openai_client is None:
            yield json.dumps({
                "type": "error",
                "message": "The AI service is not configured right now. Please try again later.",
            })
            return

        messages = [
            AIMessage(role="system", content=SMARTPYQ_SYSTEM_PROMPT),
            AIMessage(role="user", content=payload.message),
        ]
        produced = False
        try:
            stream = await ai_service.chat_completion(messages, stream=True, **chat_answer_options(payload.message))
            async for chunk in stream:
                if chunk:
                    produced = True
                    yield json.dumps({"type": "content", "content": chunk})
            if not produced:
                yield json.dumps({
                    "type": "error",
                    "message": "The AI returned an empty response. Please try again.",
                })
            else:
                yield json.dumps({"type": "done", "content": ""})
        except Exception:
            # Never leak provider errors, quota details, or stack traces.
            logger.warning("AI generation failed for an /chat/ask request", exc_info=True)
            yield json.dumps({
                "type": "error",
                "message": "Something went wrong while generating the answer. Please try again.",
            })

    return EventSourceResponse(generate(), media_type="text/plain", headers={
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    })

@router.post("/with-files", response_model=SimpleChatResponse, responses=RATE_LIMITED)
@limiter.limit("3/minute;12/hour")
async def chat_with_files(request: Request):
    """Public, stateless file questions; attachments are never published or stored."""
    from app.services.chat_attachments import attachment_slot, read_attachments, answer_attachments

    if attachment_slot.locked():
        raise HTTPException(429, "Another file request is being processed. Try again in a moment.")
    async with attachment_slot:
        prompt, session_id, parts = await read_attachments(request)
        answer = await answer_attachments(prompt, parts)
    return SimpleChatResponse(response=answer, session_id=session_id)


@router.post("/simple", response_model=SimpleChatResponse, responses=RATE_LIMITED)
@limiter.limit("20/hour")
async def simple_chat(payload: SimpleChatRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Simple chat endpoint - no authentication required"""
    query = payload.study_query if payload.study_query is not None else payload.prompt
    if intent(query, payload.study_mode, payload.study_state):
        try:
            tool_result = await study_reply(db, query, payload)
            if tool_result is not None:
                return SimpleChatResponse(response=tool_result.text, session_id=payload.session_id, study_state=tool_result.state)
        except Exception:
            logger.warning("Study tool failed in /chat/simple", exc_info=True)
            raise HTTPException(status_code=503, detail="The SmartPYQ study library could not be reached. Please retry.")
    try:
        from app.utils.math_answer import exact_arithmetic
        answer = exact_arithmetic(payload.prompt)
        if answer is not None:
            return SimpleChatResponse(response=answer, session_id=payload.session_id)
        from app.utils.ai import get_ai_response, ai_service, is_math_query
        has_ai = (ai_service.gemini_client is not None) or (ai_service.openai_client is not None)

        if not has_ai:
            if is_math_query(payload.prompt):
                raise HTTPException(status_code=503, detail="Math answer generation is temporarily unavailable. Please retry.")
            prompt_lower = payload.prompt.lower()
            if any(w in prompt_lower for w in ["paper", "pyq", "previous", "question"]):
                response = "You can find previous year papers in the PYQ Hub! Navigate to the PYQ Hub section to browse papers by stream, semester, and subject."
            elif any(w in prompt_lower for w in ["upload", "submit", "add"]):
                response = "To upload a paper, go to the Upload page. You can upload PDF or image files with stream, semester, subject, and year info."
            elif any(w in prompt_lower for w in ["hi", "hello", "hey", "help"]):
                response = "Hello! I am SmartPYQ study assistant. I can help with finding papers, study tips, exam patterns, and navigating the platform. How can I help?"
            elif any(w in prompt_lower for w in ["study", "exam", "prepare", "tip"]):
                response = "Study tips: 1. Practice with PYQs 2. Focus on repeated questions 3. Time management 4. Revise regularly 5. Analyze patterns"
            else:
                response = "I am in basic mode (AI API not configured). I can help you navigate: PYQ Hub for papers, Upload to share papers, Search to find papers, Analysis for exam patterns."
            return SimpleChatResponse(response=response, session_id=payload.session_id)

        result = await get_ai_response(prompt=payload.prompt)
        return SimpleChatResponse(response=result.content, session_id=payload.session_id)
    except HTTPException:
        raise
    except Exception:
        # Never present a navigation response as a worked mathematical answer.
        from app.utils.ai import is_math_query
        if is_math_query(payload.prompt):
            raise HTTPException(status_code=503, detail="Math answer generation failed. Please retry.")
        # Preserve navigation fallback for non-math requests.
        prompt_lower = payload.prompt.lower()
        if any(w in prompt_lower for w in ["paper", "pyq", "previous", "question"]):
            response = "You can find previous year papers in the PYQ Hub! Navigate to browse papers by stream, semester, and subject."
        elif any(w in prompt_lower for w in ["upload", "submit", "add"]):
            response = "To upload a paper, go to the Upload page. You can upload PDF or image files."
        elif any(w in prompt_lower for w in ["hi", "hello", "hey", "help"]):
            response = "Hello! I am SmartPYQ study assistant. I can help with finding papers, study tips, and exam patterns. How can I help?"
        elif any(w in prompt_lower for w in ["study", "exam", "prepare", "tip"]):
            response = "Study tips: 1. Practice with PYQs 2. Focus on repeated questions 3. Time management 4. Revise regularly 5. Analyze patterns"
        else:
            response = "I am in basic mode. I can help navigate: PYQ Hub for papers, Upload to share, Search to find papers, Analysis for patterns."
        return SimpleChatResponse(response=response, session_id=payload.session_id)

@router.post("/", response_model=ChatResponse, responses={**RATE_LIMITED, **UNAUTHORIZED})
@limiter.limit("60/hour")
async def chat(
    payload: ChatRequest,
    request: Request,
    chat_service: ChatService = Depends(get_chat_service),
    current_user: User = Depends(get_current_active_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    client_ip: str = Depends(get_client_ip)
):
    """Send chat message to AI assistant

    Processes user message and returns AI response. Creates a new session
    if session_id is not provided. Streaming requests go to /chat/stream.
    """
    try:
        result = await chat_service.chat(
            chat_request=ChatRequestSchema(
                prompt=payload.prompt,
                session_id=payload.session_id,
                metadata=payload.metadata
            ),
            user=current_user,
            ip_address=client_ip
        )

        return ChatResponse(
            session_id=result.session_id,
            message_id=result.message_id,
            response=result.content,
            tokens_used=result.tokens_used,
            model_used=None,
            created_at=result.timestamp or datetime.utcnow()
        )

    except ValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except RateLimitError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Chat processing failed. Please try again."
        )

@router.post("/stream", responses={**RATE_LIMITED, **UNAUTHORIZED})
@limiter.limit("60/hour")
async def chat_stream(
    payload: ChatRequest,
    request: Request,
    chat_service: ChatService = Depends(get_chat_service),
    current_user: User = Depends(get_current_active_user),
    current_tenant: Tenant = Depends(get_current_tenant),
    client_ip: str = Depends(get_client_ip)
):
    """Stream chat response using Server-Sent Events

    Returns streaming response for real-time chat experience.
    Each chunk contains partial response content.
    """
    async def generate_stream() -> AsyncGenerator[str, None]:
        stream_session_id = payload.session_id or "unknown"
        try:
            async for chunk in chat_service.stream_chat(
                chat_request=ChatRequestSchema(
                    prompt=payload.prompt,
                    session_id=payload.session_id,
                    metadata=payload.metadata
                ),
                user=current_user,
                ip_address=client_ip
            ):
                chunk_type = chunk.get('type')
                if chunk_type == 'session':
                    stream_session_id = chunk['session_id']
                    yield StreamChunk(session_id=stream_session_id, content='').model_dump_json()
                elif chunk_type == 'content':
                    yield StreamChunk(session_id=stream_session_id, content=chunk['content'], tokens_used=chunk.get('tokens_used')).model_dump_json()
                elif chunk_type == 'complete':
                    yield StreamChunk(session_id=stream_session_id, content='', finished=True, tokens_used=chunk.get('total_tokens')).model_dump_json()
                    break
                elif chunk_type == 'error':
                    yield StreamChunk(session_id=stream_session_id, content='', finished=True, error=chunk.get('error')).model_dump_json()
                    break

        except ValidationError as e:
            yield StreamChunk(
                session_id=stream_session_id,
                content="",
                finished=True,
                error=str(e)
            ).model_dump_json()

        except RateLimitError as e:
            yield StreamChunk(
                session_id=stream_session_id,
                content="",
                finished=True,
                error=f"Rate limit exceeded: {str(e)}"
            ).model_dump_json()

        except Exception as e:
            yield StreamChunk(
                session_id=stream_session_id,
                content="",
                finished=True,
                error="Chat processing failed. Please try again."
            ).model_dump_json()

    return EventSourceResponse(
        generate_stream(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*"
        }
    )

@router.get("/sessions", response_model=SessionListResponse, responses=UNAUTHORIZED)
async def get_user_sessions(
    page: int = 1,
    per_page: int = 20,
    chat_service: ChatService = Depends(get_chat_service),
    current_user: User = Depends(get_current_active_user)
):
    """Get user's chat sessions

    Returns paginated list of user's chat sessions with basic info.
    """
    try:
        sessions = await chat_service.get_user_sessions(
            user=current_user,
            page=page,
            limit=per_page
        )

        return SessionListResponse(
            sessions=[
                ChatSession(
                    id=s.id,
                    session_uuid=s.session_uuid,
                    started_at=s.started_at,
                    message_count=s.message_count,
                    total_tokens=s.total_tokens_used
                )
                for s in sessions
            ],
            total=len(sessions)
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve chat sessions"
        )

@router.get("/{session_id}/history", response_model=ChatHistoryResponse, responses={**UNAUTHORIZED, **NOT_FOUND})
async def get_chat_history(
    session_id: str,
    chat_service: ChatService = Depends(get_chat_service),
    current_user: User = Depends(get_current_active_user)
):
    """Get chat session history

    Returns complete message history for specified session.
    Only accessible by session owner.
    """
    try:
        session = await chat_service.get_session(session_uuid=session_id, user=current_user)
        history = await chat_service.get_chat_history(session_uuid=session_id, user=current_user)

        return ChatHistoryResponse(
            session=ChatSession(
                id=session.id,
                session_uuid=session.session_uuid,
                started_at=session.started_at,
                message_count=session.message_count,
                total_tokens=session.total_tokens_used
            ),
            messages=[
                ChatMessage(
                    id=m.id,
                    role=m.role,
                    content=m.content,
                    tokens_used=m.tokens_used,
                    created_at=m.created_at
                )
                for m in history.messages
            ]
        )

    except NotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found"
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve chat history"
        )

@router.delete("/{session_id}", responses={**UNAUTHORIZED, **NOT_FOUND})
async def delete_chat_session(
    session_id: str,
    chat_service: ChatService = Depends(get_chat_service),
    current_user: User = Depends(get_current_active_user),
    client_ip: str = Depends(get_client_ip)
):
    """Delete chat session

    Permanently removes chat session and all associated messages.
    Only accessible by session owner.
    """
    try:
        await chat_service.delete_session(
            session_uuid=session_id,
            user=current_user,
            ip_address=client_ip
        )

        return {"message": "Chat session deleted successfully"}

    except NotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found"
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete chat session"
        )

# WebSocket endpoint for real-time chat (alternative to SSE)
@router.websocket("/ws/{session_id}")
async def websocket_chat(
    websocket,
    session_id: str,
    # Note: WebSocket authentication would need custom implementation
    # current_user: User = Depends(get_current_active_user)  # Not supported in WebSocket
):
    """WebSocket endpoint for real-time chat

    Alternative to SSE for browsers that prefer WebSocket connections.
    Requires custom authentication via query params or headers.
    """
    await websocket.accept()

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)

            # TODO: Implement WebSocket authentication
            # For now, this is a placeholder implementation

            # Process chat message
            # This would integrate with chat_service.stream_chat

            # Send response back to client
            await websocket.send_text(json.dumps({
                "type": "message",
                "content": "WebSocket chat not fully implemented yet",
                "session_id": session_id
            }))

    except Exception as e:
        await websocket.send_text(json.dumps({
            "type": "error",
            "message": "Connection error occurred"
        }))
    finally:
        await websocket.close()
