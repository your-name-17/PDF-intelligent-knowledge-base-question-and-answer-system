"""POST /api/upload — 上传 PDF（或 txt/md）并写入向量库。"""

from fastapi import APIRouter, File, Query, UploadFile

from app.schemas import UploadResponse
from app.services.rag_service import save_and_ingest

router = APIRouter(prefix="/api", tags=["upload"])


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(
    file: UploadFile = File(..., description="PDF / TXT / Markdown"),
    reset: bool = Query(False, description="True 时清空旧集合再入库"),
) -> UploadResponse:
    result = await save_and_ingest(file, reset=reset)
    return UploadResponse(
        filename=result["filename"],
        pages=int(result["pages"]),
        chunks=int(result["chunks"]),
        embedder=str(result["embedder"]),
        collection=result.get("collection") or {},
        message=str(result.get("message") or "上传并入库成功"),
    )
