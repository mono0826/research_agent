import type { AgentStep } from "../types";
import { formatProgressMessage } from "../userMessages";

interface Props {
  steps: AgentStep[];
  currentMessage: string;
}

const STATUS_ICON: Record<string, string> = {
  running: "◎",
  done: "✓",
  error: "✕",
  warning: "⚠",
  skipped: "○",
};

export default function ProgressPanel({ steps, currentMessage }: Props) {
  return (
    <div className="progress-panel">
      <div className="progress-current">
        <div className="spinner" />
        <p>{currentMessage || "正在准备…"}</p>
      </div>
      {steps.length > 0 && (
        <ul className="progress-steps">
          {steps.map((s, i) => (
            <li key={`${s.agent}-${i}`} className={`progress-step ${s.status}`}>
              <span className="step-icon">{STATUS_ICON[s.status] ?? "·"}</span>
              <span className="step-msg">{formatProgressMessage(s)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
