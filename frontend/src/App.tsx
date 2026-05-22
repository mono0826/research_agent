import { useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import { runResearchStream } from "./api";
import PaperList from "./components/PaperList";
import ProgressPanel from "./components/ProgressPanel";
import RelevanceGraph from "./components/RelevanceGraph";
import { formatErrorMessage, formatProgressMessage } from "./userMessages";
import type { AgentStep, ResearchResponse } from "./types";

const EXAMPLES = [
  "大语言模型推理加速",
  "多智能体强化学习",
  "图神经网络知识图谱",
  "扩散模型图像生成",
];

export default function App() {
  const [direction, setDirection] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ResearchResponse | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [liveSteps, setLiveSteps] = useState<AgentStep[]>([]);
  const [currentMessage, setCurrentMessage] = useState("");

  const selectedPaper = useMemo(
    () => result?.papers.find((p) => p.id === selectedId) ?? null,
    [result, selectedId]
  );

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const q = direction.trim();
    if (q.length < 2) {
      setError("请输入至少 2 个字符的研究方向");
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    setSelectedId(null);
    setLiveSteps([]);
    setCurrentMessage("正在搜索论文…");

    await runResearchStream(q, {
      onStep: (step) => {
        setLiveSteps((prev) => [...prev, step]);
        setCurrentMessage(formatProgressMessage(step));
      },
      onComplete: (data) => {
        setResult(data);
        setLiveSteps(data.agent_steps);
        setCurrentMessage("分析完成");
        if (data.papers[0]) setSelectedId(data.papers[0].id);
        setLoading(false);
      },
      onError: (msg) => {
        setError(formatErrorMessage(msg));
        setLoading(false);
      },
    });
  }

  const displaySteps = result?.agent_steps ?? liveSteps;

  return (
    <div className="app">
      <header className="hero">
        <div className="hero-inner">
          <span className="eyebrow">智能文献研究</span>
          <h1>论文精读与综述生成系统</h1>
          <p>
            {/* 输入研究方向，自动检索相关论文、计算相关度，并以知识图谱呈现论文与方向的关联；多智能体协作生成文献综述。 */}
          </p>
          <form className="search-form" onSubmit={handleSubmit}>
            <input
              type="text"
              placeholder="例如：基于检索增强生成的领域问答系统"
              value={direction}
              onChange={(e) => setDirection(e.target.value)}
              disabled={loading}
            />
            <button type="submit" disabled={loading}>
              {loading ? "分析中…" : "开始研究"}
            </button>
          </form>
          <div className="examples">
            {EXAMPLES.map((ex) => (
              <button
                key={ex}
                type="button"
                className="chip"
                disabled={loading}
                onClick={() => setDirection(ex)}
              >
                {ex}
              </button>
            ))}
          </div>
          {error && <p className="error">{error}</p>}
        </div>
      </header>

      {loading && (
        <div className="loading-panel">
          <ProgressPanel steps={liveSteps} currentMessage={currentMessage} />
        </div>
      )}

      {result && !loading && (
        <main className="main">
          <section className="panel graph-panel">
            <h2>相关度知识图谱</h2>
            <p className="subtitle">
              中心节点为研究方向；论文节点大小与连线粗细反映相关度
            </p>
            <RelevanceGraph
              key={`graph-${result.graph.nodes.length}-${result.graph.edges.length}`}
              graph={result.graph}
              onNodeClick={(id) => {
                if (result.papers.some((p) => p.id === id)) setSelectedId(id);
              }}
            />
          </section>

          <section className="panel list-panel">
            <h2>论文列表（按相关度排序）</h2>
            <PaperList
              papers={result.papers}
              selectedId={selectedId}
              onSelect={setSelectedId}
            />
          </section>

          {selectedPaper && (
            <section className="panel detail-panel">
              <h2>论文详情</h2>
              <h3>{selectedPaper.title}</h3>
              <p className="meta">
                相关度 {Math.round(selectedPaper.relevance_score * 100)}% ·{" "}
                {selectedPaper.relevance_label}
              </p>
              <p>{selectedPaper.abstract}</p>
            </section>
          )}

          <section className="panel survey-panel">
            <h2>文献综述</h2>
            {displaySteps.length > 0 && (
              <ul className="steps">
                {displaySteps.map((s, i) => (
                  <li key={i} className={s.status}>
                    {formatProgressMessage(s)}
                  </li>
                ))}
              </ul>
            )}
            <article className="markdown-body">
              <ReactMarkdown>{result.survey}</ReactMarkdown>
            </article>
          </section>
        </main>
      )}

      <footer className="footer">
        数据来源：IEEE · arXiv · 知网（CNKI）
      </footer>
    </div>
  );
}
