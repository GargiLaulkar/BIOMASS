"""Authenticated, rate-limited API endpoint for BioPlan AI chat."""
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.app.api.auth import get_client_ip
from backend.app.auth_utils import get_current_user
from backend.app.schemas.schemas import ChatRequest, ChatResponse
from backend.app.services.chat import (
    ChatNotConfiguredError,
    ChatServiceError,
    generate_response,
)


router = APIRouter(prefix="/api", tags=["Chat"])

CHAT_RATE_LIMIT_WINDOW = 60.0
CHAT_MAX_REQUESTS = 20
_chat_requests = defaultdict(deque)


def check_chat_rate_limit(client_ip: str) -> None:
    now = time.time()
    timestamps = _chat_requests[client_ip]
    while timestamps and timestamps[0] <= now - CHAT_RATE_LIMIT_WINDOW:
        timestamps.popleft()
    if len(timestamps) >= CHAT_MAX_REQUESTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many chat requests. Please try again in a minute.",
            headers={"Retry-After": "60"},
        )
    timestamps.append(now)


def reset_chat_rate_limiter() -> None:
    """Reset local limiter state for isolated tests."""
    _chat_requests.clear()


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    request: Request,
    current_user=Depends(get_current_user),
):
    """Generate a concise assistant reply for an authenticated BioPlan AI user."""
    # Authentication is deliberately required, matching existing user-data endpoints.
    # `current_user` also ensures a valid, non-revoked access token.
    del current_user
    check_chat_rate_limit(get_client_ip(request))
    try:
        response = generate_response(payload.message, payload.history)
    except ChatNotConfiguredError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Chat is not configured. Please contact support.",
        )
    except ChatServiceError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Chat is temporarily unavailable. Please try again later.",
        )
    return ChatResponse(response=response)
