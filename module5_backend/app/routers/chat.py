"""POST /api/chat — 基于知识库问答。"""

from fastapi import APIRouter

from app.schemas import ChatRequest, ChatResponse
from app.services.rag_service import chat_with_kb

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest) -> ChatResponse:
    result = chat_with_kb(
        question=body.question,
        session_id=body.session_id,
        top_k=body.top_k,
        mock=body.mock,
    )
    return ChatResponse(**result)
