"""CrewAI 大模型配置（DashScope 等原生 provider，不依赖 LiteLLM）。"""

from __future__ import annotations

import logging
import os

from crewai import LLM

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


def apply_llm_environment(settings: Settings | None = None) -> Settings:
    """将 .env 中的模型配置同步到进程环境变量（供 CrewAI 环境变量回退使用）。"""
    s = settings or get_settings()
    if s.openai_api_key:
        os.environ["OPENAI_API_KEY"] = s.openai_api_key
        # DashScope 原生 provider 优先读取 DASHSCOPE_API_KEY
        os.environ["DASHSCOPE_API_KEY"] = s.openai_api_key
    if s.openai_api_base:
        os.environ["OPENAI_API_BASE"] = s.openai_api_base
        os.environ["OPENAI_BASE_URL"] = s.openai_api_base
        os.environ["DASHSCOPE_BASE_URL"] = s.openai_api_base
    model = s.crewai_model
    os.environ["OPENAI_MODEL_NAME"] = model
    os.environ["MODEL"] = model
    return s


def create_crew_llm(settings: Settings | None = None) -> LLM:
    """创建显式配置的 CrewAI LLM（DashScope OpenAI 兼容模式）。"""
    s = apply_llm_environment(settings)
    if not s.openai_api_key:
        raise RuntimeError("未配置 OPENAI_API_KEY")

    provider = s.crewai_provider
    model = s.openai_model_name.strip()
    if "/" in model:
        _, _, model = model.partition("/")

    kwargs: dict = {
        "api_key": s.openai_api_key,
        "base_url": s.openai_api_base,
        "temperature": 0.7,
    }
    if provider:
        kwargs["provider"] = provider

    logger.info(
        "CrewAI LLM: model=%s provider=%s base=%s",
        model,
        provider or "(auto)",
        s.openai_api_base,
    )
    return LLM(model=model, **kwargs)
