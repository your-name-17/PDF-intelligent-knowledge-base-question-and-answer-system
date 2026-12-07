"""用 LangGraph 组织同一套 Agent（对照 react_loop.py）。

图结构（教学重点）：

  START
    ↓
  agent（Node：调 LLM，可能产生 tool_calls）
    ↓  Conditional Edge
    ├─ 有 tool_calls 且未超步数 → tools（Node：执行工具，可 HITL）
    │                                 ↓
    │                              agent（再决策）
    ├─ 无 tool_calls → finish → END
    └─ 超 max_steps → stop → END

State 在节点之间传递：messages / step / trace / answer …
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, Literal, TypedDict

import httpx
from langgraph.graph import END, START, StateGraph

from app.config import Settings
from app.agent.llm import LLMError, chat
from app.agent.react_loop import SYSTEM_PROMPT, _default_confirm, _execute_tool_calls
from app.agent.tools import TOOL_SPECS

ConfirmFn = Callable[[str, dict], bool]


class AgentState(TypedDict, total=False):
    """工作流状态：每一步读写同一份字典。"""

    messages: list[dict]
    step: int
    max_steps: int
    require_human_confirm: bool
    auto_confirm: bool
    trace: list[dict]
    answer: str
    stopped_reason: str
    # 仅运行时注入，不序列化需求；LangGraph 会原样带着走
    _confirm_fn: Any


def _last_assistant(messages: list[dict]) -> dict | None:
    for msg in reversed(messages):
        if msg.get("role") == "assistant":
            return msg
    return None


def make_graph(settings: Settings, *, confirm_fn: ConfirmFn | None = None):
    """编译 StateGraph。confirm_fn 用于 save_favorite 人工确认。"""

    def agent_node(state: AgentState) -> dict:
        step = int(state.get("step") or 0) + 1
        messages = list(state.get("messages") or [])
        with httpx.Client() as client:
            message = chat(client, settings, messages, tools=TOOL_SPECS, temperature=0.2)
        tool_calls = message.get("tool_calls") or []
        if tool_calls:
            assistant = {
                "role": "assistant",
                "content": message.get("content"),
                "tool_calls": tool_calls,
            }
        else:
            assistant = {
                "role": "assistant",
                "content": (message.get("content") or "").strip(),
            }
        return {"messages": messages + [assistant], "step": step}

    def tools_node(state: AgentState) -> dict:
        messages = list(state.get("messages") or [])
        assistant = _last_assistant(messages)
        if not assistant or not assistant.get("tool_calls"):
            return {}
        tool_messages, round_trace = _execute_tool_calls(
            assistant["tool_calls"],
            require_human_confirm=bool(state.get("require_human_confirm", True)),
            confirm_fn=state.get("_confirm_fn") or confirm_fn or _default_confirm,
            auto_confirm=bool(state.get("auto_confirm", False)),
        )
        step = int(state.get("step") or 0)
        for item in round_trace:
            item["step"] = step
        return {
            "messages": messages + tool_messages,
            "trace": list(state.get("trace") or []) + round_trace,
        }

    def finish_node(state: AgentState) -> dict:
        assistant = _last_assistant(list(state.get("messages") or []))
        content = ((assistant or {}).get("content") or "").strip()
        if not content:
            raise LLMError("模型未调用工具也未返回最终文本")
        return {"answer": content, "stopped_reason": "final_answer"}

    def stop_node(state: AgentState) -> dict:
        max_steps = int(state.get("max_steps") or settings.max_steps)
        return {
            "answer": (
                f"已达到最大执行步数 {max_steps}，为防止无限循环已停止。"
                "请缩小任务或提高 AGENT_MAX_STEPS。"
            ),
            "stopped_reason": "max_steps",
        }

    def route_after_agent(state: AgentState) -> Literal["tools", "finish", "stop"]:
        step = int(state.get("step") or 0)
        max_steps = int(state.get("max_steps") or settings.max_steps)
        assistant = _last_assistant(list(state.get("messages") or []))
        tool_calls = (assistant or {}).get("tool_calls") or []
        if tool_calls:
            # 本轮已计入 step；若下一步还要再进 agent，先在 tools 后由 agent 判断。
            # 超限时：即使还有 tool_calls 也不再执行，直接 stop。
            if step > max_steps:
                return "stop"
            return "tools"
        if step >= max_steps and not ((assistant or {}).get("content") or "").strip():
            return "stop"
        return "finish"

    def route_after_tools(state: AgentState) -> Literal["agent", "stop"]:
        step = int(state.get("step") or 0)
        max_steps = int(state.get("max_steps") or settings.max_steps)
        if step >= max_steps:
            return "stop"
        return "agent"

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tools_node)
    graph.add_node("finish", finish_node)
    graph.add_node("stop", stop_node)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges(
        "agent",
        route_after_agent,
        {"tools": "tools", "finish": "finish", "stop": "stop"},
    )
    graph.add_conditional_edges(
        "tools",
        route_after_tools,
        {"agent": "agent", "stop": "stop"},
    )
    graph.add_edge("finish", END)
    graph.add_edge("stop", END)

    return graph.compile()


def run_graph_agent(
    settings: Settings,
    user_query: str,
    *,
    confirm_fn: ConfirmFn | None = None,
    auto_confirm: bool = False,
) -> dict[str, Any]:
    """运行 LangGraph Agent，返回与 react_loop 同形状的结果。"""
    query = user_query.strip()
    if not query:
        raise LLMError("用户问题不能为空")

    app = make_graph(settings, confirm_fn=confirm_fn)
    initial: AgentState = {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": query},
        ],
        "step": 0,
        "max_steps": settings.max_steps,
        "require_human_confirm": settings.require_human_confirm,
        "auto_confirm": auto_confirm,
        "trace": [],
        "answer": "",
        "stopped_reason": "",
        "_confirm_fn": confirm_fn,
    }
    # recursion_limit：图层面的硬顶（节点跳转次数）；业务上还有 max_steps
    final = app.invoke(initial, config={"recursion_limit": max(10, settings.max_steps * 4)})
    return {
        "answer": final.get("answer") or "",
        "trace": final.get("trace") or [],
        "steps": int(final.get("step") or 0),
        "stopped_reason": final.get("stopped_reason") or "final_answer",
        "mode": "langgraph",
    }


def describe_graph() -> str:
    """给 CLI / LEARN 用的 ASCII 图说明。"""
    return """START → agent ──(有 tool_calls)──→ tools ──→ agent …
                │
                ├─(无 tool_calls)→ finish → END
                └─(超 max_steps)→ stop → END

Node = 一步计算（调模型 / 跑工具 / 收尾）
Edge = 固定跳转；Conditional Edge = 按 State 选下一节点
State = messages + step + trace + answer …
"""
