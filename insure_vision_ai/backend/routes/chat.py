"""
Virtual Assistant API Routes for InsureVisionAI.
Rule-based conversational assistance for safety, claims, emergency protocols,
and roadside service guidance.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from models.schemas import ChatRequest, ChatResponse
from services.chat_service import chat_service
from utils.security import get_current_user

router = APIRouter(prefix="/chat", tags=["Virtual Assistant"])
optional_bearer = HTTPBearer(auto_error=False)


@router.post("", response_model=ChatResponse)
def chat_assistant(
    payload: ChatRequest,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(optional_bearer),
):
    """
    Interact with the InsureVisionAI safety and roadside virtual assistant.
    Provides immediate action items for accidents, insurance guidance,
    emergency helplines, and towing services.
    """
    if payload.incident_id and credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to ask Sarathi about a saved incident.",
        )
    current_user = get_current_user(credentials) if credentials else None
    try:
        response_data = chat_service.answer(
            payload.message,
            user_id=str(current_user["id"]) if current_user else None,
            incident_id=payload.incident_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return ChatResponse(**response_data)

