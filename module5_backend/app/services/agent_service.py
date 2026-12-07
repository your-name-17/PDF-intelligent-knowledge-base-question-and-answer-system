"""Agent 业务封装：HTTP 下默认 auto_confirm，避免阻塞等待终端输入。"""

from __future__ import annotations

import uuid

from app.agent.graph_agent import run_graph_agent
from app.agent.llm import LLMError
from app.agent.react_loop import run_react_agent, run_react_mock
from app.config import Settings
from app.database import add_history
from app.exceptions import AppError, ValidationAppError


def run_agent_task(
    *,
    task: str,
    session_id: str | None,
    mode: str,
    auto_confirm: bool,
    mock: bool,
) -> dict:
    sid = session_id or uuid.uuid4().hex
    query = task.strip()
    if not query:
        raise ValidationAppError("task 不能为空")

    try:
        if mock:
            result = run_react_mock(query)
        else:
            settings = Settings.from_env(require_llm=True)
            if mode == "graph":
                result = run_graph_agent(settings, query, auto_confirm=auto_confirm)
            else:
                result = run_react_agent(settings, query, auto_confirm=auto_confirm)
    except LLMError as exc:
        raise AppError(str(exc), status_code=400, error_type="agent_error") from exc
    except Exception as exc:  # noqa: BLE001
        raise AppError(f"Agent 执行失败: {exc}", status_code=500, error_type="agent_error") from exc

    history_id = add_history(
        session_id=sid,
        kind="agent",
        question=query,
        answer=result.get("answer") or "",
        meta={
            "trace": result.get("trace") or [],
            "steps": result.get("steps"),
            "stopped_reason": result.get("stopped_reason"),
            "mode": result.get("mode"),
            "mock": mock,
        },
    )
    return {
        "session_id": sid,
        "history_id": history_id,
        "task": query,
        "answer": result.get("answer") or "",
        "steps": int(result.get("steps") or 0),
        "stopped_reason": result.get("stopped_reason") or "",
        "mode": result.get("mode") or mode,
        "trace": result.get("trace") or [],
    }
