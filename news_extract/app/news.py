"""新闻的读入、校验和结果写出。"""

import json
from dataclasses import dataclass
from pathlib import Path


class NewsFileError(Exception):
    """新闻文件缺失、不是合法 JSON，或字段不符合约定。"""


@dataclass
class News:
    id: int
    content: str

    @classmethod
    def from_dict(cls, raw: dict) -> "News":
        if not isinstance(raw, dict):
            raise NewsFileError(f"每条新闻必须是对象，实际是: {type(raw).__name__}")
        if "id" not in raw or "content" not in raw:
            raise NewsFileError(f"新闻缺少 id 或 content: {raw}")
        content = str(raw["content"]).strip()
        if not content:
            raise NewsFileError(f"id={raw['id']} 的正文是空的")
        return cls(id=int(raw["id"]), content=content)


def load_news(path: Path) -> list[News]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise NewsFileError(f"找不到文件: {path}") from exc

    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise NewsFileError(f"JSON 格式错误: {exc}") from exc

    if not isinstance(raw, list) or not raw:
        raise NewsFileError("新闻文件的顶层必须是非空数组")

    news = [News.from_dict(item) for item in raw]
    ids = [item.id for item in news]
    if len(ids) != len(set(ids)):
        raise NewsFileError(f"存在重复 id: {ids}")
    return news


def save_results(path: Path, results: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
