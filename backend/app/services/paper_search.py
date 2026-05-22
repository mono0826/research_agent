"""论文检索：仅 IEEE、arXiv、知网（千帆站点过滤 + arXiv API 补足）。"""

from __future__ import annotations

import re
from collections.abc import Callable

import arxiv

from app.config import get_settings
from app.models.schemas import AgentStep
from app.services.paper_sites import is_allowed_paper_url
from app.services.qianfan_search import search_qianfan
from app.services.types import RawPaper, normalize_paper_id

ProgressCallback = Callable[[AgentStep], None]
_normalize_id = normalize_paper_id


def search_arxiv(query: str, max_results: int = 15) -> list[RawPaper]:
    client = arxiv.Client()
    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.Relevance,
    )
    papers: list[RawPaper] = []
    for result in client.results(search):
        paper_id = result.entry_id.split("/")[-1]
        year = result.published.year if result.published else None
        papers.append(
            RawPaper(
                id=normalize_paper_id("arxiv", paper_id),
                title=result.title.replace("\n", " ").strip(),
                authors=[a.name for a in result.authors],
                year=year,
                abstract=(result.summary or "").replace("\n", " ").strip(),
                url=result.entry_id,
                source="arxiv",
            )
        )
    return papers


def _filter_allowed(papers: list[RawPaper]) -> list[RawPaper]:
    return [p for p in papers if is_allowed_paper_url(p.url)]


def _dedupe_by_title(papers: list[RawPaper]) -> list[RawPaper]:
    seen: set[str] = set()
    unique: list[RawPaper] = []
    for p in papers:
        key = re.sub(r"\s+", " ", p.title.lower().strip())
        if key in seen:
            continue
        seen.add(key)
        unique.append(p)
    return unique


def search_papers(
    query: str,
    max_results: int = 15,
    on_step: ProgressCallback | None = None,
) -> list[RawPaper]:
    settings = get_settings()
    provider = settings.paper_search_provider.lower()
    papers: list[RawPaper] = []

    use_qianfan = provider in ("qianfan", "hybrid", "auto") and settings.qianfan_api_key
    use_arxiv_api = provider in ("arxiv", "hybrid", "auto")

    if use_qianfan:
        result = search_qianfan(query, max_results, on_step=on_step)
        papers.extend(_filter_allowed(result.papers))

    if use_arxiv_api:
        arxiv_count = sum(1 for p in papers if p.source == "arxiv")
        if arxiv_count < max_results and len(papers) < max_results:
            need = max_results - len(papers)
            if need > 0:
                if on_step:
                    on_step(
                        AgentStep(
                            agent="arXiv API",
                            status="running",
                            message="正在通过 arXiv 官方接口补充检索…",
                        )
                    )
                extra = search_arxiv(query, need)
                papers.extend(extra)
                if on_step:
                    on_step(
                        AgentStep(
                            agent="arXiv API",
                            status="done",
                            message=f"arXiv API 补充 {len(extra)} 篇",
                        )
                    )

    if not papers and not use_qianfan:
        if on_step:
            on_step(
                AgentStep(
                    agent="arXiv API",
                    status="running",
                    message="正在通过 arXiv 检索论文…",
                )
            )
        papers = search_arxiv(query, max_results)
        if on_step:
            on_step(
                AgentStep(
                    agent="arXiv API",
                    status="done",
                    message=f"arXiv 检索到 {len(papers)} 篇",
                )
            )

    return _filter_allowed(_dedupe_by_title(papers))[:max_results]




    return _filter_allowed(_dedupe_by_title(papers))[:max_results]


