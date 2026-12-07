"""统一从环境变量读配置。密钥绝不写进源代码。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CHROMA_DIR = ROOT / "chroma_db"
UPLOAD_DIR = ROOT / "uploads"
DATA_DIR = ROOT / "data"
KNOWLEDGE_DIR = DATA_DIR / "knowledge"
NEWS_CACHE = DATA_DIR / "news_cache.json"
FAVORITES_PATH = DATA_DIR / "favorites.json"
DB_PATH = Path(os.getenv("DB_PATH", str(ROOT / "data" / "app.db")))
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
    chunk_overlap: int = 100
    top_k: int = 4
    max_steps: int = 8
    require_human_confirm: bool = False  # HTTP 服务默认自动确认写操作
    host: str = "0.0.0.0"
    port: int = 8000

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
        max_steps = int(os.getenv("AGENT_MAX_STEPS", "8"))
        require_human = os.getenv("REQUIRE_HUMAN_CONFIRM", "false").strip().lower() in {
            "1",
            "true",
            "yes",
            "y",
        }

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
            max_steps=max(1, max_steps),
            require_human_confirm=require_human,
            host=os.getenv("APP_HOST", "0.0.0.0"),
            port=int(os.getenv("APP_PORT", "8000")),
        )
