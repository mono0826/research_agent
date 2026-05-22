"""OpenAI 兼容 Embedding API 客户端（支持 DashScope 等）。"""

from __future__ import annotations

import httpx
import numpy as np

from app.config import get_settings


def _normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1, norms)
    return vectors / norms


def get_embeddings(texts: list[str]) -> np.ndarray:
    if not texts:
        return np.array([])

    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("未配置 OPENAI_API_KEY，无法调用 Embedding API")

    url = f"{settings.openai_api_base.rstrip('/')}/embeddings"
    headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }

    all_vectors: list[list[float]] = []
    batch_size = 10

    with httpx.Client(timeout=90.0) as client:
        for i in range(0, len(texts), batch_size):
            chunk = texts[i : i + batch_size]
            resp = client.post(
                url,
                headers=headers,
                json={
                    "model": settings.embedding_model_name,
                    "input": chunk,
                    "encoding_format": "float",
                },
            )
            resp.raise_for_status()
            data = resp.json()
            items = sorted(data["data"], key=lambda x: x["index"])
            all_vectors.extend([item["embedding"] for item in items])

    return _normalize(np.array(all_vectors, dtype=np.float32))


def cosine_similarities(query_vec: np.ndarray, doc_vecs: np.ndarray) -> np.ndarray:
    """query_vec shape (d,), doc_vecs shape (n, d)."""
    if doc_vecs.size == 0:
        return np.array([])
    return np.dot(doc_vecs, query_vec)
