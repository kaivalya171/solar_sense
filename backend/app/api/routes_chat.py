"""Streaming Advisor chat and reply feedback (Requirements 11.x, 12.2–12.4)."""

from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agents.context import AgentContext
from app.agents.coordinator import build_coordinator, chat_events
from app.api.routes_bill_extract import require_llm
from app.core.plans.store import Feedback
from app.deps import confirmed_profile

router = APIRouter(tags=["advisor"])
IST = ZoneInfo("Asia/Kolkata")


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    site_id: str
    page: str = "advisor"
    message: str = Field(min_length=1, max_length=2000)


class FeedbackRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message_id: str = Field(min_length=1, max_length=100)
    rating: Literal["up", "down"]


def _session_manager(request: Request, session_id: str):
    s = request.app.state.settings
    if not s.sessions_bucket:
        return None
    from strands.session import S3SessionManager

    return S3SessionManager(session_id=session_id, bucket=s.sessions_bucket, prefix="advisor/",
                            region_name=s.aws_region)


@router.post("/chat")
async def chat(body: ChatRequest, request: Request) -> StreamingResponse:
    require_llm(request)
    confirmed_profile(request, body.site_id)
    state = request.app.state
    now = datetime.now(IST)
    ctx = AgentContext(state.services, state.plan_store, state.notifier, body.site_id, now)
    manager = _session_manager(request, body.session_id)
    history = [] if manager else state.sessions.get(body.session_id)
    agent, trace, context = build_coordinator(state.model_factory, ctx, body.page, history, manager)

    def remember(a) -> None:
        if manager is None:
            state.sessions.put(body.session_id, a.messages)

    return StreamingResponse(chat_events(agent, trace, context, body.message, body.site_id, remember),
                             media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/chat/feedback", status_code=204)
def chat_feedback(body: FeedbackRequest, request: Request) -> Response:
    request.app.state.plan_store.record_feedback(Feedback(session_id=body.session_id, message_id=body.message_id,
                                                          rating=body.rating, created_at=datetime.now(IST)))
    return Response(status_code=204)
