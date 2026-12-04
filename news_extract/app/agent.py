"""模块 2 验收核心：Structured Output + Function Calling 循环。

流程：
1. 用户输入新闻原文
2. 模型先抽取 title / keywords / summary（结构化 JSON）
3. 模型再决定是否调用 search_web / query_news_db
4. 程序执行工具，把结果回填给模型
5. 模型产出最终 JSON
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.llm import LLMError, Settings
from app.tools import TOOL_SPECS, run_tool

EXTRACT_SYSTEM = """你是新闻结构化助手。
根据用户给出的新闻原文，只输出一个 JSON 对象，不要 Markdown，不要解释。
格式严格为：
{"title": "不超过30字", "summary": "不超过80字", "keywords": ["3到5个关键词"]}
"""

AGENT_SYSTEM = """你是新闻分析 Agent。你会收到：
1. 已抽取的 title / summary / keywords
2. 可选的工具调用结果

你的目标：综合原文信息与工具结果，输出最终 JSON（不要 Markdown）：
{
  "title": "...",
  "summary": "...",
  "keywords": ["..."],
  "tool_used": ["search_web 或 query_news_db，可多选，也可为空数组"],
  "enrichment": [
    {"source": "web|db", "title": "...", "detail": "..."}
  ],
  "final_insight": "一句话洞察，结合工具结果；若无工具结果则基于原文"
}

调用工具的规则：
- 关键词偏时事、技术热点、需要外部佐证 → 调用 search_web
- 关键词能在本地库对照（如 AI、大模型、Agent、新能源）→ 调用 query_news_db
- 两类都需要时可以都调
- 工具结果已经足够时，不要再调工具，直接输出最终 JSON
"""


def _chat(
    client: httpx.Client,
    settings: Settings,
    messages: list[dict],
    *,
    tools: list[dict] | None = None,
    temperature: float = 0.2,
) -> dict:
    payload: dict[str, Any] = {
        "model": settings.model,
        "temperature": temperature,
        "messages": messages,
    }
    if tools:
        payload["tools"] = tools
        # auto：模型自己决定要不要调工具
        payload["tool_choice"] = "auto"

    headers = {"Content-Type": "application/json"}
    if settings.api_key:
        headers["Authorization"] = f"Bearer {settings.api_key}"

    response = client.post(
        f"{settings.base_url}/chat/completions",
        headers=headers,
        json=payload,
        timeout=90.0,
    )
    response.raise_for_status()
    body = response.json()
    try:
        return body["choices"][0]["message"]
    except (KeyError, IndexError) as exc:
        raise LLMError(f"响应缺少 message: {body}") from exc


def _parse_json_object(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1]
        cleaned = cleaned.rsplit("```", 1)[0].strip()
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise LLMError("模型返回的不是 JSON 对象")
    return data


def extract_structured(client: httpx.Client, settings: Settings, news_text: str) -> dict:
    """第一步：只要结构化字段。这里用「prompt 约束 JSON」，兼容大多数国内兼容接口。"""
    message = _chat(
        client,
        settings,
        [
            {"role": "system", "content": EXTRACT_SYSTEM},
            {"role": "user", "content": f"新闻原文：\n{news_text}"},
        ],
        temperature=0.1,
    )
    content = message.get("content") or ""
    data = _parse_json_object(content)
    title = str(data.get("title", "")).strip()
    summary = str(data.get("summary", "")).strip()
    keywords = data.get("keywords")
    if not title or not summary or not isinstance(keywords, list) or not keywords:
        raise LLMError(f"抽取结果缺字段: {data}")
    return {
        "title": title,
        "summary": summary,
        "keywords": [str(k).strip() for k in keywords if str(k).strip()],
    }


def _execute_tool_calls(tool_calls: list[dict]) -> list[dict]:
    """把模型的 tool_calls 变成 role=tool 的消息，供下一轮对话使用。"""
    tool_messages: list[dict] = []
    for call in tool_calls:
        call_id = call.get("id", "")
        function = call.get("function") or {}
        name = function.get("name", "")
        raw_args = function.get("arguments") or "{}"
        try:
            arguments = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            if not isinstance(arguments, dict):
                arguments = {}
        except json.JSONDecodeError:
            arguments = {}
            result: object = {"error": f"无法解析参数: {raw_args}"}
        else:
            result = run_tool(name, arguments)

        tool_messages.append(
            {
                "role": "tool",
                "tool_call_id": call_id,
                "content": json.dumps(result, ensure_ascii=False),
            }
        )
    return tool_messages


def enrich_with_tools(
    client: httpx.Client,
    settings: Settings,
    news_text: str,
    extracted: dict,
    *,
    max_rounds: int = 3,
) -> dict:
    """第二步：Function Calling 循环，直到模型给出最终 JSON 或达到轮次上限。"""
    messages: list[dict] = [
        {"role": "system", "content": AGENT_SYSTEM},
        {
            "role": "user",
            "content": (
                f"原文：\n{news_text}\n\n"
                f"已抽取：\n{json.dumps(extracted, ensure_ascii=False)}\n\n"
                "请按规则决定是否调用工具，并最终只输出约定 JSON。"
            ),
        },
    ]

    trace: list[dict] = []
    for _ in range(max_rounds):
        message = _chat(client, settings, messages, tools=TOOL_SPECS, temperature=0.2)
        tool_calls = message.get("tool_calls") or []

        # 模型要调工具：先把 assistant 消息原样塞回对话，再追加 tool 结果
        if tool_calls:
            messages.append(
                {
                    "role": "assistant",
                    "content": message.get("content"),
                    "tool_calls": tool_calls,
                }
            )
            tool_messages = _execute_tool_calls(tool_calls)
            messages.extend(tool_messages)
            for call, tool_msg in zip(tool_calls, tool_messages):
                fn = call.get("function") or {}
                trace.append(
                    {
                        "name": fn.get("name"),
                        "arguments": fn.get("arguments"),
                        "result": json.loads(tool_msg["content"]),
                    }
                )
            continue

        # 没有 tool_calls：期望是最终 JSON
        content = message.get("content") or ""
        final = _parse_json_object(content)
        final.setdefault("title", extracted["title"])
        final.setdefault("summary", extracted["summary"])
        final.setdefault("keywords", extracted["keywords"])
        final["_trace"] = trace
        return final

    raise LLMError(f"超过最大工具轮次 {max_rounds}，仍未得到最终 JSON")


def analyze_news(settings: Settings, news_text: str) -> dict:
    """验收入口：输入一段新闻 → 抽取 → 工具增强 → 最终 JSON。"""
    text = news_text.strip()
    if not text:
        raise LLMError("新闻原文不能为空")

    with httpx.Client() as client:
        extracted = extract_structured(client, settings, text)
        return enrich_with_tools(client, settings, text, extracted)


def analyze_news_mock(news_text: str) -> dict:
    """不访问网络：本地演示完整数据形状，方便先验收程序结构。"""
    from app.tools import query_news_db, search_web

    sentence = news_text.split("。", 1)[0]
    keywords = ["AI", "大模型", "工具调用"]
    web = search_web("AI 大模型 最新进展", limit=2)
    db = query_news_db(keywords, limit=2)
    return {
        "title": sentence[:30] or "模拟标题",
        "summary": news_text[:80],
        "keywords": keywords,
        "tool_used": ["search_web", "query_news_db"],
        "enrichment": [
            {"source": "web", "title": web[0]["title"], "detail": web[0]["snippet"]},
            {"source": "db", "title": db[0]["title"], "detail": db[0]["snippet"]},
        ],
        "final_insight": "模拟模式：程序已打通抽取→工具→JSON 的数据形状。",
        "_trace": [
            {"name": "search_web", "arguments": {"query": "AI 大模型 最新进展"}, "result": web},
            {"name": "query_news_db", "arguments": {"keywords": keywords}, "result": db},
        ],
    }
