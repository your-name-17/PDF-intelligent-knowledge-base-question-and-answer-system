"""Prompt Construction + LLM 生成，并附带引用。

关键设计：
1. 强制模型只依据参考资料回答，减少幻觉
2. 引用页码来自检索 metadata，不靠模型「猜」
"""

from __future__ import annotations

import httpx

from app.config import Settings
from app.rag.models import Answer, Citation, RetrievedChunk

SYSTEM_PROMPT = """你是企业知识库助手。你必须只根据用户提供的「参考资料」回答问题。
规则：
1. 如果资料不足以回答，明确说「根据现有资料无法确定」，不要编造。
2. 回答简洁、准确，使用中文。
3. 在回答末尾用「引用：」列出你依据的编号，例如：引用：[1][3]
"""


class GenerateError(Exception):
    """调用生成模型失败。"""


def build_context(chunks: list[RetrievedChunk]) -> str:
    lines: list[str] = []
    for i, chunk in enumerate(chunks, start=1):
        lines.append(
            f"[{i}] (来源: {chunk.source}, 第 {chunk.page} 页, 相似度: {chunk.score:.3f})\n"
            f"{chunk.page_content}"
        )
    return "\n\n".join(lines)


def build_user_prompt(question: str, chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return (
            "参考资料：\n（无）\n\n"
            f"问题：{question}\n\n"
            "请说明资料不足，无法回答。"
        )
    return f"参考资料：\n{build_context(chunks)}\n\n问题：{question}"


def chunks_to_citations(chunks: list[RetrievedChunk]) -> list[Citation]:
    return [
        Citation(
            source=chunk.source,
            page=chunk.page,
            text=chunk.page_content,
            score=chunk.score,
        )
        for chunk in chunks
    ]


def generate_answer(
    settings: Settings,
    question: str,
    chunks: list[RetrievedChunk],
) -> Answer:
    citations = chunks_to_citations(chunks)
    if not chunks:
        return Answer(
            question=question,
            answer="根据现有资料无法确定。知识库为空或没有检索到相关内容，请先上传并入库 PDF。",
            citations=[],
        )

    headers = {"Content-Type": "application/json"}
    if settings.api_key:
        headers["Authorization"] = f"Bearer {settings.api_key}"

    payload = {
        "model": settings.model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(question, chunks)},
        ],
    }

    try:
        with httpx.Client(timeout=90.0) as client:
            response = client.post(
                f"{settings.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
            content = body["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
        raise GenerateError(f"生成答案失败: {exc}") from exc

    return Answer(question=question, answer=content, citations=citations)


def mock_answer(question: str, chunks: list[RetrievedChunk]) -> Answer:
    """不调用 LLM，只演示检索 + 引用结构。"""
    if not chunks:
        return Answer(
            question=question,
            answer="[mock] 未检索到相关内容。",
            citations=[],
            mock=True,
        )
    preview = "；".join(f"第{c.page}页" for c in chunks[:3])
    return Answer(
        question=question,
        answer=(
            f"[mock] 已检索到 {len(chunks)} 个相关文本块（{preview}）。"
            "接入真实 LLM 后，这里会基于这些原文生成答案。"
        ),
        citations=chunks_to_citations(chunks),
        mock=True,
    )
