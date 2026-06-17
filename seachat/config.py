from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    db_path: str
    chroma_dir: str
    llm_api_key: str | None
    llm_base_url: str | None
    llm_model: str
    llm_reasoning_effort: str | None
    llm_thinking_enabled: bool


def load_settings() -> Settings:
    load_dotenv()
    db_path = os.getenv("SEACHAT_DB_PATH", "./data/seachat.sqlite3")
    chroma_dir = os.getenv("SEACHAT_CHROMA_DIR", "./data/chroma")
    deepseek_api_key = os.getenv("DEEPSEEK_API_KEY") or None
    deepseek_base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com") if deepseek_api_key else None
    deepseek_model = os.getenv("DEEPSEEK_MODEL", "deepseek-v4-pro")
    deepseek_reasoning_effort = os.getenv("DEEPSEEK_REASONING_EFFORT", "high") if deepseek_api_key else None
    deepseek_thinking_enabled = (os.getenv("DEEPSEEK_THINKING_ENABLED", "true").strip().lower() in {"1", "true", "yes"}) if deepseek_api_key else False

    openai_api_key = os.getenv("OPENAI_API_KEY") or None
    openai_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    llm_api_key = deepseek_api_key or openai_api_key
    llm_base_url = deepseek_base_url
    llm_model = deepseek_model if deepseek_api_key else openai_model
    llm_reasoning_effort = deepseek_reasoning_effort
    llm_thinking_enabled = deepseek_thinking_enabled
    return Settings(
        db_path=db_path,
        chroma_dir=chroma_dir,
        llm_api_key=llm_api_key,
        llm_base_url=llm_base_url,
        llm_model=llm_model,
        llm_reasoning_effort=llm_reasoning_effort,
        llm_thinking_enabled=llm_thinking_enabled,
    )
