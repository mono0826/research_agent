export interface PaperItem {
  id: string;
  title: string;
  authors: string[];
  year: number | null;
  abstract: string;
  url: string;
  source: string;
  relevance_score: number;
  relevance_label: string;
  keywords: string[];
}

export interface GraphNode {
  id: string;
  label: string;
  type: "direction" | "paper" | "keyword";
  size: number;
  meta: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  weight: number;
  label: string;
}

export interface KnowledgeGraph {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface AgentStep {
  agent: string;
  status: string;
  message: string;
}

export interface ResearchResponse {
  direction: string;
  papers: PaperItem[];
  graph: KnowledgeGraph;
  survey: string;
  agent_steps: AgentStep[];
}
