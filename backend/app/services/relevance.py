"""论文相关度：语义向量（Embedding）为主，BM25 为回退。"""

from __future__ import annotations

import logging
import re

import numpy as np
from rank_bm25 import BM25Okapi

from app.config import get_settings
from app.services.embedding_client import cosine_similarities, get_embeddings
from app.services.types import RawPaper

logger = logging.getLogger(__name__)


def _paper_text(paper: RawPaper, *, title_only: bool = False) -> str:
    if title_only:
        return paper.title.strip()
    abstract = (paper.abstract or "")[:1200]
    return f"{paper.title.strip()}\n{abstract}".strip()


def _direction_text(direction: str) -> str:
    return f"研究方向：{direction.strip()}"


def _tokenize_bm25(text: str) -> list[str]:
    """中英文混合分词，供 BM25 使用。"""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff\s]", " ", text)
    tokens: list[str] = []
    for segment in text.split():
        if re.fullmatch(r"[\u4e00-\u9fff]+", segment):
            if len(segment) <= 2:
                tokens.append(segment)
            else:
                tokens.append(segment)
                for i in range(len(segment) - 1):
                    tokens.append(segment[i : i + 2])
        elif len(segment) >= 2:
            tokens.append(segment)
    return tokens or [text[:20]] if text else ["unknown"]


def _normalize_scores(scores: np.ndarray) -> np.ndarray:
    """映射到 [0.35, 1.0] 便于前端展示。"""
    scores = np.asarray(scores, dtype=np.float64)
    if len(scores) == 0:
        return scores
    if len(scores) == 1:
        return np.array([max(float(scores[0]), 0.5)])
    lo, hi = scores.min(), scores.max()
    if hi > lo:
        return 0.35 + 0.65 * (scores - lo) / (hi - lo)
    return np.clip(scores, 0.45, 0.85)


def _score_embedding(direction: str, papers: list[RawPaper]) -> np.ndarray:
    texts = [_direction_text(direction)]
    texts.extend(_paper_text(p) for p in papers)
    vectors = get_embeddings(texts)
    query_vec = vectors[0]
    doc_vecs = vectors[1:]

    full_sims = cosine_similarities(query_vec, doc_vecs)

    # 标题单独加权，避免摘要噪声稀释相关度
    title_texts = [_paper_text(p, title_only=True) for p in papers]
    title_vectors = get_embeddings(title_texts)
    title_sims = cosine_similarities(query_vec, title_vectors)

    combined = 0.65 * full_sims + 0.35 * title_sims
    return np.clip(combined, 0, 1)


def _score_bm25(direction: str, papers: list[RawPaper]) -> np.ndarray:
    query_tokens = _tokenize_bm25(direction)
    doc_tokens = [_tokenize_bm25(_paper_text(p)) for p in papers]
    bm25 = BM25Okapi(doc_tokens)
    scores = np.array(bm25.get_scores(query_tokens), dtype=np.float64)
    return scores


def score_relevance(direction: str, papers: list[RawPaper]) -> list[tuple[RawPaper, float]]:
    if not papers:
        return []

    settings = get_settings()
    method = settings.relevance_method.lower()
    raw_scores: np.ndarray | None = None

    if method in ("embedding", "auto", "semantic"):
        try:
            raw_scores = _score_embedding(direction, papers)
            logger.info("相关度使用语义向量 Embedding 计算")
        except Exception as exc:  # noqa: BLE001
            logger.warning("Embedding 相关度失败，回退 BM25: %s", exc)
            raw_scores = None

    if raw_scores is None and method in ("bm25", "auto", "embedding", "semantic"):
        raw_scores = _score_bm25(direction, papers)
        logger.info("相关度使用 BM25 计算")

    if raw_scores is None:
        raw_scores = _score_bm25(direction, papers)

    sims = _normalize_scores(raw_scores)
    ranked = sorted(zip(papers, sims.tolist()), key=lambda x: x[1], reverse=True)
    return ranked


def relevance_label(score: float) -> str:
    if score >= 0.85:
        return "高度相关"
    if score >= 0.65:
        return "相关"
    if score >= 0.45:
        return "中等相关"
    return "弱相关"


def extract_keywords(direction: str, papers: list[RawPaper], top_k: int = 8) -> list[str]:
    """从研究方向与高相关论文标题提取图谱关键词。"""
    candidates: list[str] = []
    dir_tokens = _tokenize_bm25(direction)
    candidates.extend(t for t in dir_tokens if len(t) >= 2)

    for p in papers[:8]:
        candidates.extend(_tokenize_bm25(p.title))

    seen: set[str] = set()
    keywords: list[str] = []
    for term in candidates:
        key = term.lower()
        if key in seen or len(term) < 2:
            continue
        seen.add(key)
        keywords.append(term)
        if len(keywords) >= top_k:
            break
    return keywords[:top_k]
