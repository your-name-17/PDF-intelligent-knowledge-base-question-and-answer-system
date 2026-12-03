"""从 JSON 读取新闻，抽取标题、摘要、关键词，再写回 JSON。

用法（在项目根目录执行）：
    python -m app.main --mock
    python -m app.main
"""

import argparse
import asyncio
from pathlib import Path

from dotenv import load_dotenv

from app.llm import LLMError, Settings, extract_all, mock_extract
from app.news import NewsFileError, load_news, save_results

ROOT = Path(__file__).resolve().parent.parent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="用大模型抽取新闻标题、摘要和关键词")
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "news.json")
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "results.json")
    parser.add_argument("--mock", action="store_true", help="不调用模型，只用本地规则生成结果")
    parser.add_argument("--concurrency", type=int, default=3, help="同时发出的请求数")
    return parser.parse_args()


async def run(args: argparse.Namespace) -> int:
    news = load_news(args.input)
    if args.mock:
        results = [mock_extract(item) for item in news]
    else:
        settings = Settings.from_env()
        results = await extract_all(settings, news, concurrency=args.concurrency)

    save_results(args.output, results)
    failed = [item for item in results if "error" in item]
    print(f"读取 {len(news)} 条，写出 {args.output}")
    print(f"成功 {len(results) - len(failed)} 条，失败 {len(failed)} 条")
    return 1 if failed else 0


def main() -> None:
    load_dotenv(ROOT / ".env")
    args = parse_args()
    try:
        code = asyncio.run(run(args))
    except (NewsFileError, LLMError) as exc:
        print(f"无法完成: {exc}")
        raise SystemExit(1) from exc
    raise SystemExit(code)


if __name__ == "__main__":
    main()
