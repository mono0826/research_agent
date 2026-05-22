from typing import Any

from pydantic import BaseModel, Field


class ResearchRequest(BaseModel):
    direction: str = Field(..., min_length=2, max_length=500, description="研究方向")
    max_papers: int | None = Field(None, ge=3, le=30, description="检索论文数量上限")


class PaperItem(BaseModel):
    id: str
    title: str
    authors: list[str] = []
    year: int | None = None
    abstract: str = ""
    url: str = ""
    source: str = "arxiv"
    relevance_score: float = Field(ge=0, le=1, description="与研究方向的相关度 0-1")
    relevance_label: str = ""
    keywords: list[str] = []


class GraphNode(BaseModel):
    id: str
    label: str
    type: str  # direction | paper | keyword
    size: float = 20
    meta: dict[str, Any] = {}


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    weight: float = Field(ge=0, le=1)
    label: str = ""


class KnowledgeGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class AgentStep(BaseModel):
    agent: str
    status: str
    message: str = ""


class ResearchResponse(BaseModel):
    direction: str
    papers: list[PaperItem]
    graph: KnowledgeGraph
    survey: str = ""
    agent_steps: list[AgentStep] = []
