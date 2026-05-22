"""CrewAI 自定义工具：论文检索。"""

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from app.services.paper_search import search_papers


class PaperSearchInput(BaseModel):
    query: str = Field(..., description="检索关键词或研究方向描述")
    max_results: int = Field(10, ge=3, le=25, description="返回论文数量")


class PaperSearchTool(BaseTool):
    name: str = "paper_search"
    description: str = (
        "根据研究方向检索学术论文，来源仅限 IEEE（ieeexplore.ieee.org）、"
        "arXiv（arxiv.org）与中国知网（cnki.net），返回标题、摘要与链接。"
    )
    args_schema: type[BaseModel] = PaperSearchInput

    def _run(self, query: str, max_results: int = 10) -> str:
        papers = search_papers(query, max_results)
        if not papers:
            return "未检索到相关论文，请尝试更具体的关键词。"
        lines = []
        for i, p in enumerate(papers, 1):
            authors = ", ".join(p.authors[:4])
            lines.append(
                f"{i}. [{p.source}] {p.title}\n"
                f"   作者: {authors}\n"
                f"   年份: {p.year or '未知'}\n"
                f"   摘要: {p.abstract[:400]}...\n"
                f"   链接: {p.url}\n"
            )
        return "\n".join(lines)
