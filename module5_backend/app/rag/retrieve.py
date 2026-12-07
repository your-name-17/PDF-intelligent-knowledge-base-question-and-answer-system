"""Retriever：把「问题 → Top-K 相关块」封装成一步。

本质就是：embed(query) + vector_db.similarity_search。
"""

from __future__ import annotations

from chromadb.api.models.Collection import Collection

from app.rag.embeddings import Embedder
from app.rag.models import RetrievedChunk
from app.rag.store import similarity_search


def retrieve(
    collection: Collection,
    question: str,
    embedder: Embedder,
    top_k: int = 4,
) -> list[RetrievedChunk]:
    return similarity_search(collection, question, embedder, top_k=top_k)
