"""FastAPI 应用入口。

启动（开发）：
  uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

启动后打开 http://127.0.0.1:8000/docs 可交互调试（Swagger UI）。
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import ensure_db
from app.exceptions import register_exception_handlers
from app.routers import agent, chat, health, history, upload


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 进程启动时建表，保证第一次请求不会踩「表不存在」
    ensure_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Module5 AI Backend",
        description=(
            "把 RAG 知识库与 Agent 包装成 HTTP 服务。"
            "密钥通过环境变量注入，可用 Docker 一键启动。"
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(upload.router)
    app.include_router(chat.router)
    app.include_router(agent.router)
    app.include_router(history.router)
    return app


app = create_app()
