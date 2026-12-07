"""从环境变量读取配置。路径都相对本项目根目录。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CHROMA_DIR = ROOT / "chroma_db"
UPLOAD_DIR = ROOT / "uploads"
COLLECTION_NAME = "pdf_knowledge"


class ConfigError(Exception):
    """配置不完整或非法。"""


@dataclass
class Settings:
    api_key: str
    base_url: str
    model: str
    embedding_provider: str
    embedding_api_key: str
    embedding_base_url: str
    embedding_model: str
    chunk_size: int = 500
    chunk_overlap: int =100
    top_k: int = 4

    @classmethod
    def from_env(cls, require_llm: bool = True) -> "Settings":
        load_dotenv(ROOT / ".env")
        base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        model = os.getenv("LLM_MODEL", "")
        api_key = os.getenv("LLM_API_KEY", "")
        embedding_provider = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
        embedding_api_key = os.getenv("EMBEDDING_API_KEY", "") or api_key
        embedding_base_url = os.getenv("EMBEDDING_BASE_URL", "").rstrip("/") or base_url
        embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

        if require_llm:
            if not base_url or not model:
                raise ConfigError("请在 .env 中设置 LLM_BASE_URL 和 LLM_MODEL，可参考 .env.example")
            local = "127.0.0.1" in base_url or "localhost" in base_url
            if not api_key and not local:
                raise ConfigError("请在 .env 中设置 LLM_API_KEY")

        if embedding_provider not in {"local", "openai"}:
            raise ConfigError("EMBEDDING_PROVIDER 只能是 local 或 openai")
        if embedding_provider == "openai" and not embedding_base_url:
            raise ConfigError("EMBEDDING_PROVIDER=openai 时需要 EMBEDDING_BASE_URL 或 LLM_BASE_URL")

        return cls(
            api_key=api_key,
            base_url=base_url,
            model=model,
            embedding_provider=embedding_provider,
            embedding_api_key=embedding_api_key,
            embedding_base_url=embedding_base_url,
            embedding_model=embedding_model,
        )
