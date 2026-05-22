from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# 确保任意入口导入 config 时已加载 backend/.env
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_ENV_PATH)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    openai_api_base: str = "https://api.openai.com/v1"
    openai_model_name: str = "gpt-4o-mini"
    embedding_model_name: str = "text-embedding-v3"
    relevance_method: str = "embedding"
    enable_llm_survey: bool = True

    qianfan_api_key: str = ""
    qianfan_search_url: str = "https://qianfan.baidubce.com/v2/ai_search/web_search"
    qianfan_search_edition: str = "standard"
    qianfan_search_recency: str = ""
    paper_search_provider: str = "qianfan"

    semantic_scholar_api_key: str = ""
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    max_papers: int = 15
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @field_validator("openai_api_base", mode="before")
    @classmethod
    def _merge_base_url(cls, v: str | None) -> str:
        import os

        return (
            (v or "").strip()
            or os.getenv("OPENAI_API_BASE", "").strip()
            or os.getenv("OPENAI_BASE_URL", "").strip()
            or "https://api.openai.com/v1"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def llm_configured(self) -> bool:
        return bool(self.openai_api_key.strip()) and self.enable_llm_survey

    @property
    def crewai_provider(self) -> str | None:
        """CrewAI 原生 provider；DashScope 兼容接口使用 dashscope。"""
        if "/" in self.openai_model_name:
            prefix = self.openai_model_name.split("/", 1)[0].lower()
            if prefix in ("dashscope", "openai", "deepseek", "openrouter"):
                return prefix
        base = self.openai_api_base.lower()
        if "dashscope" in base or "compatible-mode" in base:
            return "dashscope"
        return None

    @property
    def crewai_model(self) -> str:
        """CrewAI 模型标识（provider/model 或裸模型名）。"""
        name = self.openai_model_name.strip()
        if not name:
            return "gpt-4o-mini"
        if "/" in name:
            prefix, _, model_part = name.partition("/")
            if prefix.lower() == "openai" and self.crewai_provider == "dashscope":
                return f"dashscope/{model_part}"
            return name
        provider = self.crewai_provider
        if provider:
            return f"{provider}/{name}"
        return name

    @property
    def litellm_model(self) -> str:
        """兼容旧字段名，实际走 CrewAI 原生 provider。"""
        return self.crewai_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
