"""百度千帆 AI 搜索 API：https://qianfan.baidubce.com/v2/ai_search/web_search"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from app.config import get_settings
from app.models.schemas import AgentStep
from app.services.paper_sites import (
    SITE_GROUPS,
    detect_paper_source,
    is_allowed_paper_url,
)
from app.services.types import RawPaper, normalize_paper_id


def _char_units(text: str) -> int:
    units = 0
    for ch in text:
        units += 2 if "\u4e00" <= ch <= "\u9fff" else 1
    return units


def truncate_query(text: str, max_units: int = 72) -> str:
    text = re.sub(r"\s+", " ", text.strip())
    if _char_units(text) <= max_units:
        return text
    out: list[str] = []
    units = 0
    for ch in text:
        need = 2 if "\u4e00" <= ch <= "\u9fff" else 1
        if units + need > max_units:
            break
        out.append(ch)
        units += need
    return "".join(out)


def build_paper_query(direction: str, platform: str = "") -> str:
    """构造检索 query；platform 为 arxiv/ieee/cnki 时追加平台提示。"""
    hints = {
        "arxiv": "arXiv",
        "ieee": "IEEE",
        "cnki": "知网",
    }
    hint = hints.get(platform, "")
    base = f"{direction.strip()} {hint} 学术论文".strip()
    return truncate_query(base)


def _parse_year(date_str: str | None) -> int | None:
    if not date_str:
        return None
    m = re.search(r"(20\d{2})", date_str)
    return int(m.group(1)) if m else None


def _extract_authors(text: str) -> list[str]:
    patterns = [
        r"作者[：:]\s*([^\n；;。]+)",
        r"Authors?[：:]\s*([^\n；;。]+)",
        r"by\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,4})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            raw = m.group(1)
            parts = re.split(r"[,，、;；]| and ", raw)
            authors = [p.strip() for p in parts if p.strip() and len(p.strip()) < 60]
            if authors:
                return authors[:8]
    return []


def _reference_to_paper(ref: dict) -> RawPaper | None:
    title = (ref.get("title") or ref.get("web_anchor") or "").strip()
    url = (ref.get("url") or "").strip()
    if not title or not url:
        return None
    if not is_allowed_paper_url(url):
        return None

    abstract = (
        (ref.get("content") or "").strip()
        or (ref.get("snippet") or "").strip()
    )
    if not abstract:
        abstract = title

    source = detect_paper_source(url) or "qianfan_search"
    authors = _extract_authors(abstract)
    if not authors and ref.get("author_info"):
        name = (ref["author_info"] or {}).get("name")
        if name:
            authors = [name]

    return RawPaper(
        id=normalize_paper_id(source, url),
        title=title,
        authors=authors,
        year=_parse_year(ref.get("date")),
        abstract=abstract[:2000],
        url=url,
        source=source,
    )


@dataclass
class QianfanSearchResult:
    papers: list[RawPaper]
    request_id: str = ""
    error: str = ""


def _search_qianfan_once(
    direction: str,
    sites: list[str],
    top_k: int,
    platform: str = "",
) -> QianfanSearchResult:
    settings = get_settings()
    query = build_paper_query(direction, platform)

    body: dict = {
        "messages": [{"role": "user", "content": query}],
        "search_source": "baidu_search_v2",
        "edition": settings.qianfan_search_edition,
        "resource_type_filter": [{"type": "web", "top_k": top_k}],
        "search_filter": {"match": {"site": sites}},
    }
    recency = (settings.qianfan_search_recency or "").strip()
    if recency:
        body["search_recency_filter"] = recency

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.qianfan_api_key}",
        "X-Appbuilder-Authorization": f"Bearer {settings.qianfan_api_key}",
    }

    try:
        with httpx.Client(timeout=45.0) as client:
            resp = client.post(settings.qianfan_search_url, json=body, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        return QianfanSearchResult(papers=[], error=str(exc))

    if data.get("code"):
        return QianfanSearchResult(
            papers=[],
            error=data.get("message") or str(data.get("code")),
        )

    papers: list[RawPaper] = []
    for ref in data.get("references") or []:
        if ref.get("type") and ref.get("type") != "web":
            continue
        paper = _reference_to_paper(ref)
        if paper:
            papers.append(paper)

    return QianfanSearchResult(
        papers=papers,
        request_id=data.get("request_id", ""),
    )


PLATFORM_LABELS = {"arxiv": "arXiv", "ieee": "IEEE", "cnki": "知网"}

ProgressCallback = Callable[[AgentStep], None]


def search_qianfan(
    direction: str,
    max_results: int = 15,
    on_step: ProgressCallback | None = None,
) -> QianfanSearchResult:
    """仅在 IEEE、arXiv、知网三个平台检索。"""
    settings = get_settings()
    if not settings.qianfan_api_key:
        return QianfanSearchResult(papers=[], error="未配置 QIANFAN_API_KEY")

    per_platform = max(max_results // len(SITE_GROUPS), 5)
    top_k = min(per_platform, 20)

    merged: list[RawPaper] = []
    errors: list[str] = []
    request_id = ""

    for platform, sites in SITE_GROUPS:
        label = PLATFORM_LABELS.get(platform, platform)
        if on_step:
            on_step(
                AgentStep(
                    agent="千帆搜索",
                    status="running",
                    message=f"正在检索 {label} 论文…",
                )
            )
        result = _search_qianfan_once(direction, sites, top_k, platform)
        if result.request_id:
            request_id = result.request_id
        if result.error:
            errors.append(f"{platform}: {result.error}")
        merged.extend(result.papers)
        if on_step:
            on_step(
                AgentStep(
                    agent="千帆搜索",
                    status="done",
                    message=f"{label} 检索到 {len(result.papers)} 条结果",
                )
            )

    # 去重：按 URL
    seen: set[str] = set()
    unique: list[RawPaper] = []
    for p in merged:
        if p.url in seen:
            continue
        seen.add(p.url)
        unique.append(p)

    # 排序：arxiv > ieee > cnki，同平台按摘要长度
    order = {"arxiv": 0, "ieee": 1, "cnki": 2}
    unique.sort(key=lambda p: (order.get(p.source, 9), -len(p.abstract)))

    return QianfanSearchResult(
        papers=unique[:max_results],
        request_id=request_id,
        error="; ".join(errors) if errors and not unique else "",
    )
