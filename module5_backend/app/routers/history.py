"""GET /api/history — 查询历史对话 / Agent 任务。"""

from datetime import datetime

from fastapi import APIRouter, Query

from app.database import list_history
from app.schemas import HistoryItem, HistoryResponse

router = APIRouter(prefix="/api", tags=["history"])


@router.get("/history", response_model=HistoryResponse)
def history(
    session_id: str | None = Query(None, description="按会话过滤"),
    kind: str | None = Query(None, pattern="^(chat|agent)$", description="chat 或 agent"),
    limit: int = Query(50, ge=1, le=200),
) -> HistoryResponse:
    rows = list_history(session_id=session_id, kind=kind, limit=limit)  # type: ignore[arg-type]
    items = [
        HistoryItem(
            id=row["id"],
            session_id=row["session_id"],
            kind=row["kind"],
            question=row["question"],
            answer=row["answer"],
            meta=row.get("meta") or {},
            created_at=datetime.fromisoformat(row["created_at"]),
        )
        for row in rows
    ]
    return HistoryResponse(total=len(items), items=items)
