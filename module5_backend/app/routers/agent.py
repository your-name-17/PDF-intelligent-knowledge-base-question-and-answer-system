"""POST /api/agent — 调用 Agent 执行任务。"""

from fastapi import APIRouter

from app.schemas import AgentRequest, AgentResponse
from app.services.agent_service import run_agent_task

router = APIRouter(prefix="/api", tags=["agent"])


@router.post("/agent", response_model=AgentResponse)
def agent(body: AgentRequest) -> AgentResponse:
    result = run_agent_task(
        task=body.task,
        session_id=body.session_id,
        mode=body.mode,
        auto_confirm=body.auto_confirm,
        mock=body.mock,
    )
    return AgentResponse(**result)
