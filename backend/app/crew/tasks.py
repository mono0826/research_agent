from crewai import Task

from app.crew.agents import (
    create_literature_scout,
    create_paper_analyst,
    create_survey_writer,
)


def create_research_tasks(direction: str, paper_context: str) -> tuple:
    scout = create_literature_scout()
    analyst = create_paper_analyst()
    writer = create_survey_writer()

    search_task = Task(
        description=(
            f"针对研究方向「{direction}」执行论文检索。\n"
            "1. 使用 paper_search 工具检索 10-15 篇相关论文；\n"
            "2. 按相关度列出 Top 论文，说明每篇与方向的关系；\n"
            "3. 输出 Markdown 列表，包含标题、年份、核心贡献一句话。"
        ),
        expected_output="一份包含 8-15 篇论文的 Markdown 检索报告，按相关度排序。",
        agent=scout,
    )

    analysis_task = Task(
        description=(
            f"基于以下已检索论文信息，对研究方向「{direction}」进行精读分析：\n\n"
            f"{paper_context}\n\n"
            "请对每篇高相关论文输出：研究问题、方法、主要结论、局限性。"
        ),
        expected_output="每篇核心论文一段结构化精读笔记（Markdown）。",
        agent=analyst,
        context=[search_task],
    )

    survey_task = Task(
        description=(
            f"综合检索与精读结果，为「{direction}」撰写完整文献综述。\n"
            "结构：1) 研究背景 2) 主要技术路线对比 3) 代表性工作 4) 研究空白 5) 未来方向。\n"
            "使用中文，1500-2500 字，Markdown 格式。"
        ),
        expected_output="完整的中文文献综述（Markdown），含小节标题与引用论文标题。",
        agent=writer,
        context=[search_task, analysis_task],
    )

    return search_task, analysis_task, survey_task, [scout, analyst, writer]
