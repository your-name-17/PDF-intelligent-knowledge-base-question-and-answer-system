"""Chunking：按字符切分，并保留重叠窗口。

为什么切：
1. 控制送入模型的 Token
2. 避免整篇向量化丢失局部语义
3. 块太大带噪声，块太小丢上下文

Overlap 防止关键句刚好被切断。
"""

from __future__ import annotations

from app.rag.models import Chunk, Document


def split_documents(
    documents: list[Document],
    chunk_size: int = 500,
    chunk_overlap: int = 100,
) -> list[Chunk]:
    if chunk_size <= 0:
        raise ValueError("chunk_size 必须 > 0")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap 必须满足 0 <= overlap < chunk_size")

    chunks: list[Chunk] = []
    global_index = 0
    for doc in documents:
        pieces = split_text(doc.page_content, chunk_size, chunk_overlap)
        for piece in pieces:
            chunk_id = f"{doc.source}::p{doc.page}::c{global_index}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    page_content=piece,
                    source=doc.source,
                    page=doc.page,
                    chunk_index=global_index,
                )
            )
            global_index += 1
    return chunks


def split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """滑动窗口切分：优先在段落/句号附近断开。"""
    cleaned = "\n".join(line.strip() for line in text.splitlines()).strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    step = max(chunk_size - chunk_overlap, 1)
    pieces: list[str] = []
    start = 0
    length = len(cleaned)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            end = _prefer_break(cleaned, start, end)
        piece = cleaned[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= length:
            break
        next_start = end - chunk_overlap
        # 保证窗口前进，避免死循环
        start = next_start if next_start > start else start + step

    return pieces


def _prefer_break(text: str, start: int, end: int) -> int:
    """在窗口末尾向前找更自然的断点。"""
    window = text[start:end]
    for sep in ("\n\n", "\n", "。", "！", "？", "；", "，", " "):
        pos = window.rfind(sep)
        # 断点太靠前就没意义，至少保留一半窗口
        if pos >= len(window) // 2:
            return start + pos + len(sep)
    return end
