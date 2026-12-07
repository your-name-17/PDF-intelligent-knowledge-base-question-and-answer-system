"""三个验收工具：模型只「提议调用」，真正执行的是本文件。

工具表：
- search_news      搜索最新 AI 新闻（本地缓存模拟）
- search_knowledge 检索本地知识库 Markdown
- save_favorite    保存感兴趣的新闻（写操作，可触发人工确认）
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import FAVORITES_PATH, KNOWLEDGE_DIR, NEWS_CACHE

# OpenAI / DeepSeek 兼容的 tools 声明
TOOL_SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_news",
            "description": (
                "搜索最近与 AI / Agent 相关的技术新闻。"
                "当用户要了解最新进展、报道、行业动态时调用。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词，例如 Agent、LangGraph、Tool Calling",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回条数，默认 3，最大 5",
                        "default": 3,
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": (
                "在本地知识库中检索笔记与概念解释。"
                "当需要结合已有资料、原理说明、学习笔记时调用。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "检索词，例如 ReAct、State、LangGraph",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "返回片段数，默认 3",
                        "default": 3,
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_favorite",
            "description": (
                "把值得阅读的新闻保存到收藏夹。"
                "这是写操作：仅在确定某篇文章值得收藏时调用。"
                "参数需要 title 与 url。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "文章标题"},
                    "url": {"type": "string", "description": "文章链接"},
                    "reason": {
                        "type": "string",
                        "description": "为什么值得读，一两句话",
                    },
                },
                "required": ["title", "url"],
            },
        },
    },
]

# 写操作名单：执行前可要求 Human-in-the-loop
DANGEROUS_TOOLS = frozenset({"save_favorite"})


def _load_news() -> list[dict]:
    if not NEWS_CACHE.exists():
        return []
    return json.loads(NEWS_CACHE.read_text(encoding="utf-8"))


def search_news(query: str, limit: int = 3) -> list[dict]:
    """模拟新闻搜索：按 query 与 tags/标题/摘要做关键词打分。"""
    q = (query or "").strip().lower()
    if not q:
        return []
    tokens = [t for t in q.replace(",", " ").split() if t]
    scored: list[tuple[int, dict]] = []
    for row in _load_news():
        blob = f"{row.get('title', '')} {row.get('summary', '')} {' '.join(row.get('tags', []))}".lower()
        hit = sum(1 for t in tokens if t in blob)
        if hit:
            scored.append((hit, row))
    scored.sort(key=lambda item: (item[0], item[1].get("published", "")), reverse=True)
    cap = max(1, min(int(limit or 3), 5))
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "url": r["url"],
            "published": r.get("published"),
            "summary": r.get("summary"),
            "tags": r.get("tags", []),
        }
        for _, r in scored[:cap]
    ]


def search_knowledge(query: str, limit: int = 3) -> list[dict]:
    """简单本地检索：扫 knowledge/*.md，按关键词命中段落。"""
    q = (query or "").strip().lower()
    if not q:
        return []
    tokens = [t for t in q.replace(",", " ").split() if t]
    hits: list[tuple[int, dict]] = []
    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        # 按空行切成段落
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        for i, para in enumerate(paragraphs):
            low = para.lower()
            score = sum(1 for t in tokens if t in low)
            if score:
                hits.append(
                    (
                        score,
                        {
                            "source": path.name,
                            "chunk_id": f"{path.stem}-{i}",
                            "snippet": para[:400],
                        },
                    )
                )
    hits.sort(key=lambda item: item[0], reverse=True)
    cap = max(1, min(int(limit or 3), 5))
    return [h for _, h in hits[:cap]]


def _read_favorites(path: Path = FAVORITES_PATH) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def save_favorite(
    title: str,
    url: str,
    reason: str = "",
    *,
    confirmed: bool = False,
    path: Path = FAVORITES_PATH,
) -> dict:
    """保存收藏。默认未确认时只返回 pending，不落盘——用来演示危险操作护栏。"""
    title = (title or "").strip()
    url = (url or "").strip()
    if not title or not url:
        return {"ok": False, "error": "title 与 url 不能为空"}

    item = {
        "title": title,
        "url": url,
        "reason": (reason or "").strip(),
    }

    if not confirmed:
        return {
            "ok": False,
            "pending_confirmation": True,
            "message": "写操作待人工确认。确认后请带 confirmed=true 再调用，或由 CLI 确认。",
            "item": item,
        }

    favorites = _read_favorites(path)
    # 按 url 去重
    favorites = [f for f in favorites if f.get("url") != url]
    favorites.append(item)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(favorites, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "saved": item, "total": len(favorites)}


def list_favorites(path: Path = FAVORITES_PATH) -> list[dict]:
    return _read_favorites(path)


TOOL_IMPL = {
    "search_news": search_news,
    "search_knowledge": search_knowledge,
    "save_favorite": save_favorite,
}


def run_tool(name: str, arguments: dict, *, confirmed: bool = False) -> object:
    """根据模型给出的函数名和参数，在应用侧执行工具。"""
    func = TOOL_IMPL.get(name)
    if func is None:
        return {"error": f"未知工具: {name}"}
    args = dict(arguments or {})
    try:
        if name == "save_favorite":
            # 模型不能自己把 confirmed 设成 true 绕过护栏
            args.pop("confirmed", None)
            return func(**args, confirmed=confirmed)
        return func(**args)
    except TypeError as exc:
        return {"error": f"参数错误: {exc}"}
