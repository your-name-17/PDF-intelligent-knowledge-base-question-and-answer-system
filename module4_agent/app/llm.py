"""OpenAI 兼容 Chat Completions（支持 tools / tool_calls）。"""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import Settings


class LLMError(Exception):
    """模型调用或解析失败。"""


def chat(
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


def parse_json_object(text: str) -> dict:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1]
        cleaned = cleaned.rsplit("```", 1)[0].strip()
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise LLMError("模型返回的不是 JSON 对象")
    return data
