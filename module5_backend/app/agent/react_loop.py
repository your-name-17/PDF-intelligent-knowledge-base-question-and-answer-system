"""手写 ReAct / Agent Loop（不依赖 LangGraph）。

循环：
  Thought（模型内隐） → Action（tool_calls） → Observation（工具结果） → …
直到模型不再调工具，或达到 max_steps。

这是理解 Agent 的核心文件：模块 2 的 Function Calling 在这里变成多轮自主决策。
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx

from app.config import Settings
from app.agent.llm import LLMError, chat
from app.agent.tools import DANGEROUS_TOOLS, TOOL_SPECS, run_tool

SYSTEM_PROMPT = """你是 AI 研究助手 Agent。你可以调用工具完成任务，不要假装已经搜索过。

可用工具：
- search_news：搜最新 AI/Agent 新闻
- search_knowledge：查本地知识库笔记
- save_favorite：收藏值得阅读的文章（写操作）

典型任务处理顺序建议：
1. 先 search_news 找最近进展
2. 再 search_knowledge 结合本地资料
3. 汇总后，对最值得读的 1～2 篇调用 save_favorite
4. 工具结果足够后，用中文给出最终总结（不要再调工具）

规则：
- 根据用户目标自主决定工具与顺序，可多次调用
- 信息不足再搜；已经够了就输出最终答案
- 最终答案要包含：进展要点、与知识库的对照、已建议/已请求收藏的文章
"""


ConfirmFn = Callable[[str, dict], bool]


def _default_confirm(name: str, arguments: dict) -> bool:
    """CLI 默认：在终端询问是否执行危险工具。"""
    print("\n[Human-in-the-loop] 危险/写操作待确认")
    print(f"  tool: {name}")
    print(f"  args: {json.dumps(arguments, ensure_ascii=False)}")
    answer = input("确认执行？[y/N] ").strip().lower()
    return answer in {"y", "yes"}


def _execute_tool_calls(
    tool_calls: list[dict],
    *,
    require_human_confirm: bool,
    confirm_fn: ConfirmFn | None,
    auto_confirm: bool,
) -> tuple[list[dict], list[dict]]:
    """执行工具，返回 (tool messages, trace entries)。"""
    tool_messages: list[dict] = []
    trace: list[dict] = []
    confirmer = confirm_fn or _default_confirm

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
            confirmed = False
        else:
            confirmed = False
            if name in DANGEROUS_TOOLS and require_human_confirm:
                if auto_confirm:
                    confirmed = True
                else:
                    confirmed = confirmer(name, arguments)
            elif name not in DANGEROUS_TOOLS:
                confirmed = False  # 对非危险工具无意义；save_favorite 才用
            # 非危险工具：confirmed 忽略；危险工具：按确认结果
            if name in DANGEROUS_TOOLS:
                result = run_tool(name, arguments, confirmed=confirmed)
            else:
                result = run_tool(name, arguments)

        tool_messages.append(
            {
                "role": "tool",
                "tool_call_id": call_id,
                "content": json.dumps(result, ensure_ascii=False),
            }
        )
        trace.append(
            {
                "name": name,
                "arguments": arguments if isinstance(arguments, dict) else {},
                "result": result,
                "confirmed": confirmed if name in DANGEROUS_TOOLS else None,
            }
        )
    return tool_messages, trace


def run_react_agent(
    settings: Settings,
    user_query: str,
    *,
    confirm_fn: ConfirmFn | None = None,
    auto_confirm: bool = False,
) -> dict[str, Any]:
    """运行手写 Agent Loop，返回最终文本与执行轨迹。"""
    query = user_query.strip()
    if not query:
        raise LLMError("用户问题不能为空")

    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": query},
    ]
    trace: list[dict] = []
    steps = 0

    with httpx.Client() as client:
        while steps < settings.max_steps:
            steps += 1
            message = chat(client, settings, messages, tools=TOOL_SPECS, temperature=0.2)
            tool_calls = message.get("tool_calls") or []

            if tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": message.get("content"),
                        "tool_calls": tool_calls,
                    }
                )
                tool_messages, round_trace = _execute_tool_calls(
                    tool_calls,
                    require_human_confirm=settings.require_human_confirm,
                    confirm_fn=confirm_fn,
                    auto_confirm=auto_confirm,
                )
                messages.extend(tool_messages)
                for item in round_trace:
                    item["step"] = steps
                trace.extend(round_trace)
                continue

            # 无 tool_calls → 终答
            content = (message.get("content") or "").strip()
            if not content:
                raise LLMError("模型未调用工具也未返回最终文本")
            return {
                "answer": content,
                "trace": trace,
                "steps": steps,
                "stopped_reason": "final_answer",
                "mode": "react",
            }

    return {
        "answer": (
            f"已达到最大执行步数 {settings.max_steps}，为防止无限循环已停止。"
            "请缩小任务或提高 AGENT_MAX_STEPS。"
        ),
        "trace": trace,
        "steps": steps,
        "stopped_reason": "max_steps",
        "mode": "react",
    }


def run_react_mock(user_query: str) -> dict[str, Any]:
    """不访问模型：固定演示「搜新闻 → 查知识库 → 请求收藏」的轨迹形状。"""
    from app.agent.tools import save_favorite, search_knowledge, search_news

    news = search_news("Agent", limit=3)
    knowledge = search_knowledge("ReAct LangGraph State", limit=2)
    pending = save_favorite(
        news[0]["title"],
        news[0]["url"],
        reason="覆盖 LangGraph 工作流，值得精读",
        confirmed=False,
    )
    saved = save_favorite(
        news[0]["title"],
        news[0]["url"],
        reason="覆盖 LangGraph 工作流，值得精读",
        confirmed=True,
    )
    answer = (
        f"（mock）针对「{user_query.strip() or 'Agent 进展'}」：\n"
        f"1. 新闻要点：{news[0]['title']} — {news[0]['summary']}\n"
        f"2. 知识库对照：{knowledge[0]['snippet'][:120]}…\n"
        f"3. 已收藏：{saved.get('saved', {}).get('title')}\n"
        "完整 Agent 会自行决定工具顺序；此处只演示数据形状。"
    )
    return {
        "answer": answer,
        "trace": [
            {"step": 1, "name": "search_news", "arguments": {"query": "Agent"}, "result": news},
            {
                "step": 2,
                "name": "search_knowledge",
                "arguments": {"query": "ReAct LangGraph State"},
                "result": knowledge,
            },
            {
                "step": 3,
                "name": "save_favorite",
                "arguments": {
                    "title": news[0]["title"],
                    "url": news[0]["url"],
                    "reason": "覆盖 LangGraph 工作流，值得精读",
                },
                "result": pending,
                "confirmed": False,
            },
            {
                "step": 3,
                "name": "save_favorite",
                "arguments": {
                    "title": news[0]["title"],
                    "url": news[0]["url"],
                    "reason": "覆盖 LangGraph 工作流，值得精读",
                },
                "result": saved,
                "confirmed": True,
            },
        ],
        "steps": 3,
        "stopped_reason": "final_answer",
        "mode": "mock",
    }
