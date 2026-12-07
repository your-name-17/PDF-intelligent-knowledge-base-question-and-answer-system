"""RAG 业务封装：上传入库 + 问答。"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile

from app.config import UPLOAD_DIR, Settings
from app.database import add_history, add_upload
from app.exceptions import AppError, ValidationAppError
from app.rag.pipeline import PipelineError, ask, ingest_file


ALLOWED_SUFFIXES = {".pdf", ".txt", ".md", ".markdown"}


async def save_and_ingest(file: UploadFile, *, reset: bool = False) -> dict:
    if not file.filename:
        raise ValidationAppError("缺少文件名")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ValidationAppError(f"仅支持 {sorted(ALLOWED_SUFFIXES)}，收到: {suffix or '(无后缀)'}")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex[:8]}_{Path(file.filename).name}"
    dest = UPLOAD_DIR / safe_name
    content = await file.read()
    if not content:
        raise ValidationAppError("上传文件为空")
    dest.write_bytes(content)

    try:
        settings = Settings.from_env(require_llm=False)
        result = ingest_file(dest, settings, reset=reset, save_upload_copy=False)
    except PipelineError as exc:
        dest.unlink(missing_ok=True)
        raise AppError(str(exc), status_code=400, error_type="ingest_error") from exc
    except Exception as exc:  # noqa: BLE001
        dest.unlink(missing_ok=True)
        raise AppError(f"入库失败: {exc}", status_code=500, error_type="ingest_error") from exc

    add_upload(
        filename=file.filename,
        stored_path=str(dest),
        pages=int(result.get("pages") or 0),
        chunks=int(result.get("chunks") or 0),
    )
    return {
        "filename": file.filename,
        "stored_as": safe_name,
        "pages": result.get("pages", 0),
        "chunks": result.get("chunks", 0),
        "embedder": result.get("embedder", ""),
        "collection": result.get("collection") or {},
        "message": "上传并入库成功",
    }


def chat_with_kb(
    *,
    question: str,
    session_id: str | None,
    top_k: int | None,
    mock: bool,
) -> dict:
    sid = session_id or uuid.uuid4().hex
    q = question.strip()
    if not q:
        raise ValidationAppError("question 不能为空")

    try:
        settings = Settings.from_env(require_llm=not mock)
        answer = ask(q, settings, top_k=top_k, mock=mock)
    except PipelineError as exc:
        raise AppError(str(exc), status_code=400, error_type="chat_error") from exc
    except Exception as exc:  # noqa: BLE001
        raise AppError(f"问答失败: {exc}", status_code=500, error_type="chat_error") from exc

    payload = answer.to_dict()
    history_id = add_history(
        session_id=sid,
        kind="chat",
        question=q,
        answer=payload["answer"],
        meta={"citations": payload.get("citations", []), "mock": payload.get("mock", False)},
    )
    return {
        "session_id": sid,
        "history_id": history_id,
        "question": payload["question"],
        "answer": payload["answer"],
        "citations": payload.get("citations", []),
        "mock": payload.get("mock", False),
    }
