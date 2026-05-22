import type { AgentStep } from "./types";

/** 将内部进度转换为用户可见文案（不含后端/技术术语） */
export function formatProgressMessage(step: AgentStep): string {
  const msg = step.message;

  if (msg.includes("arXiv") && msg.includes("检索")) {
    return step.status === "done"
      ? msg.replace(/检索到|千帆搜索/g, "").trim() || "arXiv 论文搜索完成"
      : "正在从 arXiv 搜索论文…";
  }
  if (msg.includes("IEEE") && msg.includes("检索")) {
    return step.status === "done" ? "IEEE 论文搜索完成" : "正在从 IEEE 搜索论文…";
  }
  if (msg.includes("知网") && msg.includes("检索")) {
    return step.status === "done" ? "知网论文搜索完成" : "正在从知网搜索论文…";
  }
  if (msg.includes("arXiv") && (msg.includes("补充") || msg.includes("API"))) {
    return step.status === "done" ? "已补充 arXiv 论文" : "正在补充搜索 arXiv 论文…";
  }
  if (msg.includes("开始检索") || msg.includes("检索论文")) {
    return "正在搜索论文…";
  }
  if (msg.includes("检索完成") || msg.includes("检索到")) {
    return msg.replace(/（[^）]*）/g, "").replace(/IEEE · arXiv · 知网/g, "各数据源") || "论文搜索完成";
  }
  if (msg.includes("相关度") || msg.includes("语义向量")) {
    return step.status === "done" ? "论文相关度分析完成" : "正在分析论文与方向的相关度…";
  }
  if (msg.includes("知识图谱") || msg.includes("图谱")) {
    return step.status === "done" ? "论文关联图谱已生成" : "正在整理论文关联关系…";
  }
  if (step.agent === "文献检索专家" || msg.includes("文献检索")) {
    return step.status === "done" ? "文献列表整理完成" : "正在整理论文列表…";
  }
  if (step.agent === "论文精读分析师" || msg.includes("精读")) {
    return step.status === "done" ? "论文精读分析完成" : "正在精读分析论文…";
  }
  if (step.agent === "综述撰写专家" || msg.includes("综述")) {
    return step.status === "done" ? "文献综述撰写完成" : "正在撰写文献综述…";
  }
  if (msg.includes("多智能体") || msg.includes("大模型") || step.agent === "CrewAI") {
    if (step.status === "warning" || step.status === "skipped") {
      return "已根据检索结果生成简要综述";
    }
    return step.status === "done" ? "文献综述撰写完成" : "正在撰写文献综述…";
  }
  if (msg.includes("全部任务完成") || msg.includes("全部完成")) {
    return "分析完成";
  }
  if (step.status === "error") {
    return "论文搜索未找到结果，请换关键词重试";
  }
  if (step.status === "warning" || step.status === "skipped") {
    return "已根据检索结果生成简要综述";
  }

  return (
    msg
      .replace(/千帆搜索|CrewAI|LLM|API|OPENAI|QIANFAN/gi, "")
      .replace(/正在调用\s*/g, "正在")
      .replace(/多智能体/g, "")
      .trim() || "处理中…"
  );
}

export function formatErrorMessage(raw: string): string {
  const lower = raw.toLowerCase();
  if (
    lower.includes("econnrefused") ||
    lower.includes("fetch") ||
    lower.includes("network") ||
    raw.includes("后端") ||
    raw.includes("uvicorn") ||
    raw.includes("127.0.0.1")
  ) {
    return "暂时无法完成分析，请稍后重试";
  }
  if (raw.includes("API") && raw.includes("Key")) {
    return "服务暂不可用，请稍后重试";
  }
  if (raw.includes("解析")) {
    return "结果处理失败，请重新提交";
  }
  if (raw.length > 100 || raw.includes("Error") || raw.includes("Exception")) {
    return "分析过程中出现问题，请稍后重试";
  }
  return formatProgressMessage({
    agent: "系统",
    status: "error",
    message: raw,
  });
}
