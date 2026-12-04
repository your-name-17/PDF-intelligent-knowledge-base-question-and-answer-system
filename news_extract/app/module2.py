"""模块 2 验收入口。

用法（项目根目录）：
    python -m app.module2 --mock
    python -m app.module2
    python -m app.module2 --text "今天大模型推理成本继续下降……"
    python -m app.module2 --file data/news.json --id 1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from app.agent import analyze_news, analyze_news_mock
from app.llm import LLMError, Settings
from app.news import NewsFileError, load_news

ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="模块2：抽取 + 工具调用 + JSON 结果")
    parser.add_argument("--text", type=str, help="直接传入新闻原文")
    parser.add_argument("--file", type=Path, help="从 JSON 新闻文件读取")
    parser.add_argument("--id", type=int, default=1, help="配合 --file，选择新闻 id")
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "output" / "module2_result.json",
        help="结果写出路径",
    )
    parser.add_argument("--mock", action="store_true", help="不调用模型，本地演示完整流程形状")
    return parser.parse_args()


def resolve_news_text(args: argparse.Namespace) -> str:
    if args.text:
        return args.text

    path = args.file or (ROOT / "data" / "news.json")
    items = load_news(path)
    for item in items:
        if item.id == args.id:
            return item.content
    raise NewsFileError(f"文件中找不到 id={args.id}")


def main() -> None:
    load_dotenv(ROOT / ".env")
    args = parse_args()
    try:
        news_text = resolve_news_text(args)
        if args.mock:
            result = analyze_news_mock(news_text)
        else:
            settings = Settings.from_env()
            result = analyze_news(settings, news_text)
    except (NewsFileError, LLMError) as exc:
        print(f"无法完成: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    args.output.parent.mkdir(parents=True, exist_ok=True)
    # _trace 留给学习调试；正式对外可删掉
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\n已写出 {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
