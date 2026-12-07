"""把 Loader → Chunk → Embed → Store → Retrieve → Generate 串成完整流水线。"""

from __future__ import annotations

import shutil
from pathlib import Path

from app.rag.chunking import split_documents
from app.config import UPLOAD_DIR, Settings
from app.rag.embeddings import Embedder, build_embedder
from app.rag.generate import GenerateError, generate_answer, mock_answer
from app.rag.load_pdf import LoadError, load_markdown, load_pdf, load_txt
from app.rag.models import Answer, Chunk, Document
from app.rag.retrieve import retrieve
from app.rag.store import (
    StoreError,
    add_chunks,
    collection_stats,
    get_client,
    get_or_create_collection,
    reset_collection,
)


class PipelineError(Exception):
    """流水线失败。"""


def load_any(path: str | Path) -> list[Document]:
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return load_pdf(file_path)
    if suffix == ".txt":
        return load_txt(file_path)
    if suffix in {".md", ".markdown"}:
        return load_markdown(file_path)
    raise LoadError(f"不支持的文件类型: {suffix}")


def ingest_file(
    path: str | Path,
    settings: Settings | None = None,
    *,
    reset: bool = False,
    save_upload_copy: bool = True,
) -> dict:
    """解析 → 切分 → 向量化 → 写入 Chroma。"""
    settings = settings or Settings.from_env(require_llm=False)
    source_path = Path(path)
    try:
        documents = load_any(source_path)
        chunks = split_documents(
            documents,
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
        if not chunks:
            raise PipelineError("切分后没有得到任何文本块")

        embedder = build_embedder(settings)
        client = get_client()
        collection = reset_collection(client) if reset else get_or_create_collection(client)
        added = add_chunks(collection, chunks, embedder)

        if save_upload_copy:
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            target = UPLOAD_DIR / source_path.name
            if source_path.resolve() != target.resolve():
                shutil.copy2(source_path, target)

        stats = collection_stats(collection)
        return {
            "source": source_path.name,
            "pages": len(documents),
            "chunks": added,
            "embedder": embedder.name,
            "collection": stats,
            "sample_chunks": [c.to_dict() for c in chunks[:3]],
        }
    except (LoadError, StoreError, ValueError) as exc:
        raise PipelineError(str(exc)) from exc


def ask(
    question: str,
    settings: Settings | None = None,
    *,
    top_k: int | None = None,
    mock: bool = False,
) -> Answer:
    """检索 Top-K → 组装 Prompt → 调用 LLM（或 mock）。"""
    settings = settings or Settings.from_env(require_llm=not mock)
    k = top_k or settings.top_k
    try:
        embedder: Embedder = build_embedder(settings)
        collection = get_or_create_collection()
        chunks = retrieve(collection, question, embedder, top_k=k)
        if mock:
            return mock_answer(question, chunks)
        return generate_answer(settings, question, chunks)
    except (StoreError, GenerateError) as exc:
        raise PipelineError(str(exc)) from exc


def inspect_chunks(path: str | Path, settings: Settings | None = None) -> list[Chunk]:
    """只做解析+切分，方便学习时观察 chunk 效果。"""
    settings = settings or Settings.from_env(require_llm=False)
    documents = load_any(path)
    return split_documents(
        documents,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
