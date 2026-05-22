"""研究流水线：检索 → 相关度 → 图谱 → CrewAI 综述（支持进度回调）。"""

from __future__ import annotations

import re
from collections.abc import Callable

from crewai import Crew, Process

from app.config import get_settings
from app.crew.tasks import create_research_tasks
from app.models.schemas import (
    AgentStep,
    PaperItem,
    ResearchResponse,
)
from app.services.graph_builder import build_knowledge_graph
from app.services.paper_search import search_papers
from app.services.relevance import extract_keywords, relevance_label, score_relevance

ProgressCallback = Callable[[AgentStep], None]


def _emit(
    steps: list[AgentStep],
    on_step: ProgressCallback | None,
    agent: str,
    status: str,
    message: str,
) -> AgentStep:
    step = AgentStep(agent=agent, status=status, message=message)
    steps.append(step)
    if on_step:
        on_step(step)
    return step


def _paper_context(papers: list[PaperItem]) -> str:
    blocks = []
    for i, p in enumerate(papers, 1):
        blocks.append(
            f"### {i}. {p.title}\n"
            f"- 相关度: {p.relevance_score:.2f} ({p.relevance_label})\n"
            f"- 作者: {', '.join(p.authors[:5])}\n"
            f"- 年份: {p.year or '未知'}\n"
            f"- 摘要: {p.abstract[:600]}\n"
            f"- 链接: {p.url}\n"
        )
    return "\n".join(blocks)


def _keywords_from_text(text: str, limit: int = 3) -> list[str]:
    tokens = re.findall(r"[a-zA-Z]{4,}|[\u4e00-\u9fff]{2,6}", text.lower())
    seen: set[str] = set()
    out: list[str] = []
    for t in tokens:
        if t in seen:
            continue
        seen.add(t)
        out.append(t)
        if len(out) >= limit:
            break
    return out


def _run_crew_stages(
    direction: str,
    paper_context: str,
    steps: list[AgentStep],
    on_step: ProgressCallback | None,
) -> str:
    """分阶段运行三个智能体，便于推送实时进度。"""
    search_task, analysis_task, survey_task, agents = create_research_tasks(
        direction, paper_context
    )
    scout, analyst, writer = agents

    _emit(steps, on_step, "文献检索专家", "running", "正在调用 LLM 整理文献检索报告…")
    search_crew = Crew(
        agents=[scout],
        tasks=[search_task],
        process=Process.sequential,
        verbose=True,
    )
    search_out = str(search_crew.kickoff())
    _emit(steps, on_step, "文献检索专家", "done", "文献检索报告已生成")

    analysis_task.description += f"\n\n## 上一轮文献检索报告\n{search_out[:4000]}"
    _emit(steps, on_step, "论文精读分析师", "running", "正在调用 LLM 精读分析论文…")
    analysis_crew = Crew(
        agents=[analyst],
        tasks=[analysis_task],
        process=Process.sequential,
        verbose=True,
    )
    analysis_out = str(analysis_crew.kickoff())
    _emit(steps, on_step, "论文精读分析师", "done", "论文精读笔记已完成")

    survey_task.description += (
        f"\n\n## 文献检索摘要\n{search_out[:2500]}\n\n"
        f"## 精读分析摘要\n{analysis_out[:2500]}"
    )
    _emit(steps, on_step, "综述撰写专家", "running", "正在调用 LLM 撰写文献综述…")
    survey_crew = Crew(
        agents=[writer],
        tasks=[survey_task],
        process=Process.sequential,
        verbose=True,
    )
    survey = str(survey_crew.kickoff())
    _emit(steps, on_step, "综述撰写专家", "done", "文献综述撰写完成")
    return survey


def run_research_pipeline(
    direction: str,
    max_papers: int | None = None,
    on_step: ProgressCallback | None = None,
) -> ResearchResponse:
    settings = get_settings()
    limit = max_papers or settings.max_papers
    steps: list[AgentStep] = []

    provider_hint = settings.paper_search_provider
    if settings.qianfan_api_key:
        provider_hint = f"{provider_hint}（IEEE · arXiv · 知网）"

    def search_progress(step: AgentStep) -> None:
        _emit(steps, on_step, step.agent, step.status, step.message)

    _emit(
        steps,
        on_step,
        "系统",
        "running",
        f"开始检索论文 · {provider_hint}",
    )

    raw_papers = search_papers(direction, limit, on_step=search_progress if on_step else None)

    if not raw_papers:
        hint = "请检查 QIANFAN_API_KEY 或尝试更具体的研究方向。"
        if not settings.qianfan_api_key and settings.paper_search_provider == "qianfan":
            hint = "未配置 QIANFAN_API_KEY；可设置 PAPER_SEARCH_PROVIDER=hybrid。"
        _emit(steps, on_step, "系统", "error", hint)
        return ResearchResponse(
            direction=direction,
            papers=[],
            graph=build_knowledge_graph(direction, [], []),
            survey="未检索到相关论文，请尝试更具体的研究方向描述。",
            agent_steps=steps,
        )

    _emit(
        steps,
        on_step,
        "系统",
        "done",
        f"检索完成，共 {len(raw_papers)} 篇（IEEE / arXiv / 知网）",
    )

    _emit(steps, on_step, "系统", "running", "正在用语义向量分析论文相关度…")
    ranked = score_relevance(direction, raw_papers)
    domain_keywords = extract_keywords(direction, raw_papers)
    _emit(steps, on_step, "系统", "done", "相关度计算与关键词提取完成")

    paper_items: list[PaperItem] = []
    for raw, score in ranked:
        kw = _keywords_from_text(f"{raw.title} {raw.abstract}", 3)
        paper_items.append(
            PaperItem(
                id=raw.id,
                title=raw.title,
                authors=raw.authors,
                year=raw.year,
                abstract=raw.abstract,
                url=raw.url,
                source=raw.source,
                relevance_score=round(float(score), 4),
                relevance_label=relevance_label(float(score)),
                keywords=kw,
            )
        )

    _emit(steps, on_step, "系统", "running", "正在构建相关度知识图谱…")
    graph = build_knowledge_graph(direction, paper_items, domain_keywords)
    _emit(
        steps,
        on_step,
        "系统",
        "done",
        f"知识图谱已生成（{len(graph.nodes)} 个节点，{len(graph.edges)} 条边）",
    )

    survey = ""
    if settings.openai_api_key or __import__("os").environ.get("OPENAI_API_KEY"):
        try:
            _emit(
                steps,
                on_step,
                "CrewAI",
                "running",
                "启动多智能体流水线（文献检索 → 精读 → 综述）…",
            )
            survey = _run_crew_stages(direction, _paper_context(paper_items), steps, on_step)
            _emit(steps, on_step, "CrewAI", "done", "多智能体协作已全部完成")
        except Exception as exc:  # noqa: BLE001
            survey = _fallback_survey(direction, paper_items)
            _emit(
                steps,
                on_step,
                "CrewAI",
                "warning",
                f"LLM 综述生成失败，已使用模板综述: {exc}",
            )
    else:
        survey = _fallback_survey(direction, paper_items)
        _emit(
            steps,
            on_step,
            "CrewAI",
            "skipped",
            "未配置 OPENAI_API_KEY，已生成模板综述",
        )

    _emit(steps, on_step, "系统", "done", "全部任务完成")
    return ResearchResponse(
        direction=direction,
        papers=paper_items,
        graph=graph,
        survey=survey,
        agent_steps=steps,
    )


def _fallback_survey(direction: str, papers: list[PaperItem]) -> str:
    lines = [
        f"# 「{direction}」文献速览\n",
        "## 高相关论文\n",
    ]
    for p in papers[:8]:
        lines.append(
            f"- **{p.title}** ({p.year or 'n.d.'}) — {p.relevance_label} "
            f"(相关度 {p.relevance_score:.0%})\n"
            f"  - {p.abstract[:280]}…\n"
        )
    lines.append(
        "\n> 配置 `OPENAI_API_KEY` 后可由 CrewAI 多智能体生成完整精读综述。"
    )
    return "\n".join(lines)
