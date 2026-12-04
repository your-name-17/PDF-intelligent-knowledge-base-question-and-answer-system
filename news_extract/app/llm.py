"""调用 OpenAI 兼容的对话接口，抽取标题、摘要和关键词。"""

import asyncio
import json
import os
from dataclasses import dataclass

import httpx

from app.news import News

SYSTEM_PROMPT = """你是新闻编辑。根据用户给出的新闻原文，抽取结构化信息。
只输出一个 JSON 对象，不要 Markdown，不要解释。
格式严格为：
{"title": "不超过30字的标题", "summary": "不超过80字的摘要", "keywords": ["3到5个关键词"]}
"""


class LLMError(Exception):
    """单条新闻调用模型失败。批处理会记下它，并继续处理其余新闻。"""


@dataclass
class Settings:
    api_key: str
    base_url: str
    model: str

    @classmethod
    def from_env(cls) -> "Settings":
        base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        model = os.getenv("LLM_MODEL", "")
        api_key = os.getenv("LLM_API_KEY", "")
        if not base_url or not model:
            raise LLMError("请在 .env 中设置 LLM_BASE_URL 和 LLM_MODEL，可参考 .env.example")
        local = "127.0.0.1" in base_url or "localhost" in base_url
        if not api_key and not local:
            raise LLMError("请在 .env 中设置 LLM_API_KEY")
        return cls(api_key=api_key, base_url=base_url, model=model)


def _parse_model_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1]
        cleaned = cleaned.rsplit("```", 1)[0].strip()
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise LLMError("模型返回的不是 JSON 对象")
    title = str(data.get("title", "")).strip()
    summary = str(data.get("summary", "")).strip()
    keywords = data.get("keywords")
    if not title or not summary or not isinstance(keywords, list) or not keywords:
        raise LLMError(f"模型返回缺少字段: {data}")
    return {
        "title": title,
        "summary": summary,
        "keywords": [str(word).strip() for word in keywords if str(word).strip()],
    }


def mock_extract(news: News) -> dict:
    """不访问网络。用来先确认文件读写和程序结构是对的。"""
    sentence = news.content.split("。", 1)[0]
    return {
        "id": news.id,
        "title": sentence[:24],
        "summary": news.content[:80],
        "keywords": ["本地模拟", "未调用模型"],
        "source": "mock",
    }


async def extract_one(
    client: httpx.AsyncClient,
    settings: Settings,
    news: News,
    semaphore: asyncio.Semaphore,
) -> dict:
    payload = {
        "model": settings.model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"新闻原文：\n{news.content}"},
        ],
    }
    headers = {"Content-Type": "application/json"}
    if settings.api_key:
        headers["Authorization"] = f"Bearer {settings.api_key}"

    async with semaphore:
        try:
            response = await client.post(
                f"{settings.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
            content = body["choices"][0]["message"]["content"]
            extracted = _parse_model_json(content)
        except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError, LLMError) as exc:
            return {"id": news.id, "error": str(exc)}

    return {"id": news.id, **extracted, "source": "llm"}


async def extract_all(settings: Settings, items: list[News], concurrency: int = 3) -> list[dict]:
    semaphore = asyncio.Semaphore(concurrency)
    timeout = httpx.Timeout(60.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        tasks = [extract_one(client, settings, item, semaphore) for item in items]
        return list(await asyncio.gather(*tasks))
