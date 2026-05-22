import logging

from crewai import Agent

from app.config import get_settings
from app.llm_setup import create_crew_llm
from app.tools.paper_tools import PaperSearchTool

logger = logging.getLogger(__name__)


def _agent_llm_kwargs() -> dict:
    settings = get_settings()
    if not settings.llm_configured:
        return {}
    try:
        return {"llm": create_crew_llm(settings)}
    except Exception as exc:  # noqa: BLE001
        logger.warning("无法创建 CrewAI LLM，将使用环境变量回退: %s", exc)
        return {}


def create_literature_scout() -> Agent:
    return Agent(
        role="文献检索专家",
        goal="根据用户给定的研究方向，检索并筛选最具代表性的学术论文",
        backstory=(
            "你是一名资深科研情报分析师，擅长使用学术数据库定位前沿论文，"
            "能快速判断论文与研究方向的相关性并给出检索摘要。"
        ),
        verbose=True,
        allow_delegation=False,
        tools=[PaperSearchTool()],
        **_agent_llm_kwargs(),
    )


def create_paper_analyst() -> Agent:
    return Agent(
        role="论文精读分析师",
        goal="对检索到的核心论文进行深度解读，提炼方法、贡献与局限",
        backstory=(
            "你拥有跨学科论文精读经验，善于从摘要与公开信息中归纳"
            "研究问题、技术路线、实验结论及可改进之处。"
        ),
        verbose=True,
        allow_delegation=False,
        **_agent_llm_kwargs(),
    )


def create_survey_writer() -> Agent:
    return Agent(
        role="综述撰写专家",
        goal="综合多篇论文的分析结果，撰写结构化的文献综述",
        backstory=(
            "你长期为实验室撰写开题与中期综述，擅长按主题脉络组织文献，"
            "输出包含背景、现状、方法对比、研究空白与未来方向的 Markdown 综述。"
        ),
        verbose=True,
        allow_delegation=False,
        **_agent_llm_kwargs(),
    )
