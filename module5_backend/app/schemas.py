"""Pydantic 模型：请求进来先验证，响应出去有固定形状。

这是 FastAPI 比 Flask 更省心的地方之一——类型声明即文档，也是校验器。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "module5-backend"
    version: str = "1.0.0"


class CitationOut(BaseModel):
    source: str
    page: int
    text: str
    score: float


class UploadResponse(BaseModel):
    filename: str
    pages: int
    chunks: int
    embedder: str
    collection: dict[str, Any] = Field(default_factory=dict)
    message: str = "上传并入库成功"


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, description="用户问题")
    session_id: str | None = Field(None, description="会话 ID，不传则自动生成")
    top_k: int | None = Field(None, ge=1, le=20)
    mock: bool = Field(False, description="True 时不调 LLM，只演示检索结构")


class ChatResponse(BaseModel):
    session_id: str
    history_id: int
    question: str
    answer: str
    citations: list[CitationOut] = Field(default_factory=list)
    mock: bool = False


class AgentRequest(BaseModel):
    task: str = Field(..., min_length=1, description="交给 Agent 的任务描述")
    session_id: str | None = None
    mode: Literal["react", "graph"] = "react"
    auto_confirm: bool = Field(
        True,
        description="HTTP 场景下默认自动确认写操作（save_favorite）",
    )
    mock: bool = False


class AgentResponse(BaseModel):
    session_id: str
    history_id: int
    task: str
    answer: str
    steps: int
    stopped_reason: str
    mode: str
    trace: list[dict[str, Any]] = Field(default_factory=list)


class HistoryItem(BaseModel):
    id: int
    session_id: str
    kind: Literal["chat", "agent"]
    question: str
    answer: str
    meta: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class HistoryResponse(BaseModel):
    total: int
    items: list[HistoryItem]


class ErrorResponse(BaseModel):
    detail: str
    error_type: str | None = None
