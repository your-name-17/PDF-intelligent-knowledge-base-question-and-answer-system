"""命令行入口：分步练习和一键问答。

用法（在 module3_rag 目录下）：
  python -m app.cli make-sample
  python -m app.cli inspect-chunks data/sample_handbook.pdf
  python -m app.cli ingest data/sample_handbook.pdf --reset
  python -m app.cli ask "年假最长可以请几天？" --mock
  python -m app.cli ask "年假最长可以请几天？"
  python -m app.cli stats
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.config import ConfigError, ROOT, Settings
from app.pipeline import PipelineError, ask, ingest_file, inspect_chunks
from app.store import collection_stats, get_or_create_collection


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="模块3：PDF RAG 知识库 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    make = sub.add_parser("make-sample", help="生成示例员工手册 PDF")
    make.add_argument(
        "--out",
        type=Path,
        default=ROOT / "data" / "sample_handbook.pdf",
        help="输出路径",
    )

    inspect_p = sub.add_parser("inspect-chunks", help="只解析+切分，不入库")
    inspect_p.add_argument("path", type=Path, help="PDF/TXT/MD 路径")
    inspect_p.add_argument("--limit", type=int, default=5, help="最多打印多少块")

    ingest_p = sub.add_parser("ingest", help="解析、切分、向量化并写入 Chroma")
    ingest_p.add_argument("path", type=Path, help="要入库的文件")
    ingest_p.add_argument("--reset", action="store_true", help="清空旧库再写入")

    ask_p = sub.add_parser("ask", help="提问并返回答案+引用")
    ask_p.add_argument("question", type=str, help="问题")
    ask_p.add_argument("--top-k", type=int, default=None, help="检索条数")
    ask_p.add_argument("--mock", action="store_true", help="不调用 LLM，只演示检索")
    ask_p.add_argument(
        "--output",
        type=Path,
        default=None,
        help="把 JSON 结果写到文件",
    )

    sub.add_parser("stats", help="查看向量库统计")
    return parser.parse_args()


def cmd_make_sample(out: Path) -> None:
    from scripts.make_sample_pdf import build_sample_pdf

    path = build_sample_pdf(out)
    print(f"已生成示例 PDF: {path}")


def cmd_inspect(path: Path, limit: int) -> None:
    settings = Settings.from_env(require_llm=False)
    chunks = inspect_chunks(path, settings)
    print(f"共切出 {len(chunks)} 块（chunk_size={settings.chunk_size}, overlap={settings.chunk_overlap}）\n")
    for chunk in chunks[:limit]:
        print(f"--- [{chunk.chunk_index}] {chunk.source} p.{chunk.page} ({len(chunk.page_content)} 字) ---")
        preview = chunk.page_content.replace("\n", " ")
        print(preview[:220] + ("..." if len(preview) > 220 else ""))
        print()


def cmd_ingest(path: Path, reset: bool) -> None:
    settings = Settings.from_env(require_llm=False)
    result = ingest_file(path, settings, reset=reset)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_ask(question: str, top_k: int | None, mock: bool, output: Path | None) -> None:
    settings = Settings.from_env(require_llm=not mock)
    answer = ask(question, settings, top_k=top_k, mock=mock)
    payload = answer.to_dict()
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    print(text)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text + "\n", encoding="utf-8")
        print(f"\n已写出 {output}", file=sys.stderr)


def cmd_stats() -> None:
    stats = collection_stats(get_or_create_collection())
    print(json.dumps(stats, ensure_ascii=False, indent=2))


def main() -> None:
    args = parse_args()
    try:
        if args.command == "make-sample":
            cmd_make_sample(args.out)
        elif args.command == "inspect-chunks":
            cmd_inspect(args.path, args.limit)
        elif args.command == "ingest":
            cmd_ingest(args.path, args.reset)
        elif args.command == "ask":
            cmd_ask(args.question, args.top_k, args.mock, args.output)
        elif args.command == "stats":
            cmd_stats()
    except (ConfigError, PipelineError) as exc:
        print(f"无法完成: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
