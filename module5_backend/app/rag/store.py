"""Vector Database：用 Chroma 持久化 chunk 向量。

每个 chunk 存三样东西：
1. embedding 向量（用于相似度计算）
2. 原文 page_content（检索后塞进 Prompt）
3. metadata：source / page（用于引用页码）
"""

from __future__ import annotations

from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection

from app.config import CHROMA_DIR, COLLECTION_NAME
from app.rag.embeddings import Embedder
from app.rag.models import Chunk, RetrievedChunk


class StoreError(Exception):
    """向量库操作失败。"""


def get_client(persist_dir: str | Path | None = None) -> chromadb.PersistentClient:
    path = Path(persist_dir) if persist_dir else CHROMA_DIR
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


def get_or_create_collection(client: chromadb.PersistentClient | None = None) -> Collection:
    chroma = client or get_client()
    return chroma.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def reset_collection(client: chromadb.PersistentClient | None = None) -> Collection:
    chroma = client or get_client()
    try:
        chroma.delete_collection(COLLECTION_NAME)
    except Exception:  # noqa: BLE001 - 集合不存在时忽略
        pass
    return get_or_create_collection(chroma)


def add_chunks(collection: Collection, chunks: list[Chunk], embedder: Embedder) -> int:
    if not chunks:
        return 0
    texts = [c.page_content for c in chunks]
    vectors = embedder.embed_documents(texts)
    if len(vectors) != len(chunks):
        raise StoreError("Embedding 数量与 chunk 数量不一致")

    collection.add(
        ids=[c.chunk_id for c in chunks],
        embeddings=vectors,
        documents=texts,
        metadatas=[
            {
                "source": c.source,
                "page": c.page,
                "chunk_index": c.chunk_index,
                "embedder": embedder.name,
            }
            for c in chunks
        ],
    )
    return len(chunks)


def similarity_search(
    collection: Collection,
    query: str,
    embedder: Embedder,
    top_k: int = 4,
) -> list[RetrievedChunk]:
    """余弦相似度 Top-K 检索。Chroma 在 cosine 空间返回的 distance 越小越相似。"""
    if top_k <= 0:
        raise ValueError("top_k 必须 > 0")
    if collection.count() == 0:
        return []

    query_vector = embedder.embed_query(query)
    result = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    ids = (result.get("ids") or [[]])[0]
    docs = (result.get("documents") or [[]])[0]
    metas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]

    retrieved: list[RetrievedChunk] = []
    for chunk_id, text, meta, distance in zip(ids, docs, metas, distances, strict=True):
        # cosine distance → 近似相似度分数，便于展示
        score = 1.0 - float(distance)
        retrieved.append(
            RetrievedChunk(
                chunk_id=str(chunk_id),
                page_content=text or "",
                source=str(meta.get("source", "unknown")),
                page=int(meta.get("page", 0)),
                score=score,
            )
        )
    return retrieved


def collection_stats(collection: Collection) -> dict:
    return {"name": collection.name, "count": collection.count()}
