"""从环境变量读取配置。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
KNOWLEDGE_DIR = DATA_DIR / "knowledge"
NEWS_CACHE = DATA_DIR / "news_cache.json"
FAVORITES_PATH = DATA_DIR / "favorites.json"


class ConfigError(Exception):
    """配置不完整或非法。"""


@dataclass
class Settings:
    api_key: str
    base_url: str
    model: str
    max_steps: int = 8
    require_human_confirm: bool = True

    @classmethod
    def from_env(cls, require_llm: bool = True) -> "Settings":
        load_dotenv(ROOT / ".env")
        base_url = os.getenv("LLM_BASE_URL", "").rstrip("/")
        model = os.getenv("LLM_MODEL", "")
        api_key = os.getenv("LLM_API_KEY", "")
        max_steps = int(os.getenv("AGENT_MAX_STEPS", "8"))
        require_human = os.getenv("REQUIRE_HUMAN_CONFIRM", "true").strip().lower() in {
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

        return cls(
            api_key=api_key,
            base_url=base_url,
            model=model,
            max_steps=max(1, max_steps),
            require_human_confirm=require_human,
        )
