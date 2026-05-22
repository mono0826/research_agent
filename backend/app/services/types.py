from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class RawPaper:
    id: str
    title: str
    authors: list[str]
    year: int | None
    abstract: str
    url: str
    source: str


def normalize_paper_id(prefix: str, raw: str) -> str:
    safe = re.sub(r"[^a-zA-Z0-9_-]", "_", raw)[:80]
    return f"{prefix}_{safe}"
