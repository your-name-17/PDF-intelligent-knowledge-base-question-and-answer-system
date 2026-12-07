"""模块 4 CLI：工具演示、手写 ReAct、LangGraph Agent。

用法（在 module4_agent 目录下）：
  python -m app.cli tools-demo
  python -m app.cli ask "帮我找最近关于 Agent 的技术进展..." --mock
  python -m app.cli ask "..." --mode react --yes
  python -m app.cli ask "..." --mode graph --yes
  python -m app.cli graph-info
  python -m app.cli favorites
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.config import ConfigError, FAVORITES_PATH, Settings
from app.graph_agent import describe_graph, run_graph_agent
from app.llm import LLMError
from app.react_loop import run_react_agent, run_react_mock
from app.tools import list_favorites, save_favorite, search_knowledge, search_news


DEFAULT_QUERY = (
    "帮我找最近关于 Agent 的技术进展，结合我知识库里的资料进行总结，并保存值得阅读的文章。"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="模块4：AI Agent CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("tools-demo", help="不调模型，单独跑三个工具")
    demo.add_argument("--query", default="Agent LangGraph", help="搜索关键词")

    ask = sub.add_parser("ask", help="运行 Agent（验收主命令）")
    ask.add_argument("question", nargs="?", default=DEFAULT_QUERY, help="用户任务")
    ask.add_argument(
        "--mode",
        choices=("react", "graph"),
        default="react",
        help="react=手写循环；graph=LangGraph",
    )
    ask.add_argument("--mock", action="store_true", help="不调 LLM，演示轨迹形状")
    ask.add_argument(
        "--yes",
        action="store_true",
        help="自动确认危险工具（save_favorite），跳过交互",
    )
    ask.add_argument("--output", type=Path, default=None, help="把 JSON 结果写到文件")

    sub.add_parser("graph-info", help="打印 LangGraph 节点/边说明")
    sub.add_parser("favorites", help="列出已收藏文章")
    return parser.parse_args()


def cmd_tools_demo(query: str) -> None:
    news = search_news(query, limit=3)
    knowledge = search_knowledge(query, limit=2)
    pending = save_favorite(
        news[0]["title"] if news else "demo",
        news[0]["url"] if news else "https://example.com",
        reason="演示未确认写操作",
        confirmed=False,
    )
    print("=== search_news ===")
    print(json.dumps(news, ensure_ascii=False, indent=2))
    print("\n=== search_knowledge ===")
    print(json.dumps(knowledge, ensure_ascii=False, indent=2))
    print("\n=== save_favorite (未确认) ===")
    print(json.dumps(pending, ensure_ascii=False, indent=2))
    print("\n提示：未确认时不会写入 data/favorites.json（Human-in-the-loop）。")


def _print_result(result: dict, output: Path | None) -> None:
    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")
        print(f"\n已写出 {output}", file=sys.stderr)


def cmd_ask(question: str, mode: str, mock: bool, yes: bool, output: Path | None) -> None:
    if mock:
        result = run_react_mock(question)
        _print_result(result, output)
        return

    settings = Settings.from_env(require_llm=True)
    if mode == "graph":
        result = run_graph_agent(settings, question, auto_confirm=yes)
    else:
        result = run_react_agent(settings, question, auto_confirm=yes)
    _print_result(result, output)


def cmd_favorites() -> None:
    items = list_favorites()
    print(json.dumps({"path": str(FAVORITES_PATH), "items": items}, ensure_ascii=False, indent=2))


def main() -> None:
    args = parse_args()
    try:
        if args.command == "tools-demo":
            cmd_tools_demo(args.query)
        elif args.command == "ask":
            cmd_ask(args.question, args.mode, args.mock, args.yes, args.output)
        elif args.command == "graph-info":
            print(describe_graph())
        elif args.command == "favorites":
            cmd_favorites()
        else:
            raise SystemExit(f"未知命令: {args.command}")
    except (ConfigError, LLMError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
