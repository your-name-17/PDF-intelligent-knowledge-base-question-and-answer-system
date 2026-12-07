"""Embedding：把文本变成向量。

语义相近的文本，在向量空间里通常距离更近——
所以用户问题不必和原文完全一致，也能被检索到。

local 模式使用「字符 n-gram + 哈希」离线向量，免下载模型，适合先跑通流程。
中文生产场景建议改用 EMBEDDING_PROVIDER=openai（如通义 text-embedding-v3）。
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

import httpx

from app.config import Settings

_TOKEN_RE = re.compile(r"[\u4e00-\u9fff]|[a-zA-Z0-9]+")


class EmbedError(Exception):
    """向量化失败。"""


class Embedder(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_query(self, text: str) -> list[float]:
        ...

    @property
    def name(self) -> str:
        ...


class LocalEmbedder:
    """离线本地向量：字符/词 unigram + bigram 哈希到固定维度，再 L2 归一化。

    优点：无需下载模型、无 API Key、中文子串匹配稳定。
    局限：真正的同义改写能力弱于神经网络 Embedding；面试时要能说清差别。
    """

    def __init__(self, dim: int = 384) -> None:
        self._dim = dim
        self._name = f"local-char-ngram-{dim}"

    @property
    def name(self) -> str:
        return self._name

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_one(text)

    def _embed_one(self, text: str) -> list[float]:
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return [0.0] * self._dim

        grams: list[str] = []
        grams.extend(tokens)
        grams.extend(f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1))

        vec = [0.0] * self._dim
        for gram in grams:
            digest = hashlib.sha256(gram.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "little") % self._dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[index] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0:
            return vec
        return [v / norm for v in vec]


class OpenAICompatibleEmbedder:
    """调用 OpenAI 兼容的 POST /embeddings。"""

    def __init__(self, settings: Settings) -> None:
        if not settings.embedding_base_url:
            raise EmbedError("缺少 EMBEDDING_BASE_URL")
        self._settings = settings
        self._name = settings.embedding_model

    @property
    def name(self) -> str:
        return self._name

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        headers = {"Content-Type": "application/json"}
        if self._settings.embedding_api_key:
            headers["Authorization"] = f"Bearer {self._settings.embedding_api_key}"
        payload = {"model": self._settings.embedding_model, "input": texts}
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    f"{self._settings.embedding_base_url}/embeddings",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                body = response.json()
                rows = sorted(body["data"], key=lambda item: item["index"])
                return [list(map(float, row["embedding"])) for row in rows]
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise EmbedError(f"Embedding 调用失败: {exc}") from exc

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def build_embedder(settings: Settings) -> Embedder:
    if settings.embedding_provider == "openai":
        return OpenAICompatibleEmbedder(settings)
    return LocalEmbedder()
