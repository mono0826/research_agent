"""构建研究方向—论文—关键词 知识图谱。"""

from __future__ import annotations

import re

from app.models.schemas import GraphEdge, GraphNode, KnowledgeGraph, PaperItem


def _kw_node_id(keyword: str) -> str:
    safe = re.sub(r"[^\w\u4e00-\u9fff-]", "_", keyword.strip())[:40]
    return f"kw_{safe or 'term'}"


def build_knowledge_graph(
    direction: str,
    papers: list[PaperItem],
    keywords: list[str],
) -> KnowledgeGraph:
    direction_id = "direction_root"
    nodes: list[GraphNode] = [
        GraphNode(
            id=direction_id,
            label=direction[:60] + ("…" if len(direction) > 60 else ""),
            type="direction",
            size=42,
            meta={"full_direction": direction},
        )
    ]
    edges: list[GraphEdge] = []

    for i, paper in enumerate(papers):
        node_size = 18 + paper.relevance_score * 22
        nodes.append(
            GraphNode(
                id=paper.id,
                label=paper.title[:50] + ("…" if len(paper.title) > 50 else ""),
                type="paper",
                size=node_size,
                meta={
                    "title": paper.title,
                    "year": paper.year,
                    "relevance_score": paper.relevance_score,
                    "relevance_label": paper.relevance_label,
                    "url": paper.url,
                    "authors": paper.authors[:5],
                },
            )
        )
        edges.append(
            GraphEdge(
                id=f"edge_dir_{paper.id}",
                source=direction_id,
                target=paper.id,
                weight=paper.relevance_score,
                label=paper.relevance_label,
            )
        )

        for kw in paper.keywords[:3]:
            kw_id = _kw_node_id(kw)
            if not any(n.id == kw_id for n in nodes):
                nodes.append(
                    GraphNode(
                        id=kw_id,
                        label=kw,
                        type="keyword",
                        size=14,
                        meta={},
                    )
                )
            edges.append(
                GraphEdge(
                    id=f"edge_{paper.id}_{kw_id}",
                    source=paper.id,
                    target=kw_id,
                    weight=min(paper.relevance_score * 0.85, 0.95),
                    label="主题",
                )
            )

    for kw in keywords:
        kw_id = _kw_node_id(kw)
        if any(n.id == kw_id for n in nodes):
            continue
        nodes.append(GraphNode(id=kw_id, label=kw, type="keyword", size=16, meta={}))
        edges.append(
            GraphEdge(
                id=f"edge_dir_{kw_id}",
                source=direction_id,
                target=kw_id,
                weight=0.55,
                label="领域关键词",
            )
        )

    # 高相关论文之间连边（共现主题）
    high = [p for p in papers if p.relevance_score >= 0.65]
    for i in range(len(high)):
        for j in range(i + 1, len(high)):
            a, b = high[i], high[j]
            shared = set(a.keywords) & set(b.keywords)
            if not shared:
                continue
            w = min(a.relevance_score, b.relevance_score) * 0.5
            edges.append(
                GraphEdge(
                    id=f"edge_paper_{a.id}_{b.id}",
                    source=a.id,
                    target=b.id,
                    weight=w,
                    label="主题相近",
                )
            )

    return KnowledgeGraph(nodes=nodes, edges=edges)
