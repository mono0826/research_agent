import type { PaperItem } from "../types";

interface Props {
  papers: PaperItem[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

function scoreColor(score: number): string {
  if (score >= 0.85) return "high";
  if (score >= 0.65) return "mid";
  if (score >= 0.45) return "low";
  return "weak";
}

export default function PaperList({ papers, selectedId, onSelect }: Props) {
  if (!papers.length) {
    return <p className="empty">暂无论文数据</p>;
  }

  return (
    <ul className="paper-list">
      {papers.map((p, idx) => (
        <li
          key={p.id}
          className={`paper-card ${selectedId === p.id ? "selected" : ""}`}
          onClick={() => onSelect(p.id)}
        >
          <div className="paper-rank">#{idx + 1}</div>
          <div className="paper-body">
            <h3>{p.title}</h3>
            <p className="meta">
              {p.authors.slice(0, 3).join(", ")}
              {p.authors.length > 3 ? " 等" : ""}
              {p.year ? ` · ${p.year}` : ""}
              <span className={`badge ${scoreColor(p.relevance_score)}`}>
                {p.relevance_label} {Math.round(p.relevance_score * 100)}%
              </span>
            </p>
            <p className="abstract">{p.abstract.slice(0, 200)}…</p>
            {p.url && (
              <a
                href={p.url}
                target="_blank"
                rel="noreferrer"
                onClick={(e) => e.stopPropagation()}
              >
                查看原文
              </a>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
