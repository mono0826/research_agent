import type { AgentStep, ResearchResponse } from "./types";

import { formatErrorMessage } from "./userMessages";



const NETWORK_ERROR = "暂时无法完成分析，请稍后重试";



export async function checkBackendHealth(): Promise<boolean> {

  try {

    const res = await fetch("/health", { signal: AbortSignal.timeout(3000) });

    return res.ok;

  } catch {

    return false;

  }

}



function handleStreamLine(

  line: string,

  callbacks: ResearchStreamCallbacks

): void {

  const trimmed = line.trim();

  if (!trimmed) return;

  let payload: { event?: string; data?: unknown };

  try {

    payload = JSON.parse(trimmed);

  } catch {

    return;

  }

  const event = payload.event;

  const data = payload.data;

  if (event === "step" && data) {

    callbacks.onStep(data as AgentStep);

  } else if (event === "result" && data) {

    callbacks.onComplete(data as ResearchResponse);

  } else if (event === "error") {

    const detail =

      typeof data === "object" && data && "detail" in data

        ? String((data as { detail: string }).detail)

        : "任务失败";

    callbacks.onError(formatErrorMessage(detail));

  }

}



export interface ResearchStreamCallbacks {

  onStep: (step: AgentStep) => void;

  onComplete: (result: ResearchResponse) => void;

  onError: (message: string) => void;

}



export interface ResearchStreamOptions {

  maxPapers?: number;

  signal?: AbortSignal;

}



export async function runResearchStream(

  direction: string,

  callbacks: ResearchStreamCallbacks,

  options: ResearchStreamOptions | number = 15

): Promise<void> {

  const maxPapers =

    typeof options === "number" ? options : (options.maxPapers ?? 15);

  const signal =

    typeof options === "number" ? undefined : options.signal;



  let res: Response;

  try {

    res = await fetch("/api/research/stream", {

      method: "POST",

      headers: {

        "Content-Type": "application/json",

        Accept: "application/x-ndjson",

      },

      body: JSON.stringify({ direction, max_papers: maxPapers }),

      signal,

    });

  } catch (err) {

    if (err instanceof DOMException && err.name === "AbortError") {

      return;

    }

    callbacks.onError(NETWORK_ERROR);

    return;

  }



  if (!res.ok) {

    const err = await res.json().catch(() => ({ detail: res.statusText }));

    callbacks.onError(formatErrorMessage(err.detail || "请求失败"));

    return;

  }



  const reader = res.body?.getReader();

  if (!reader) {

    callbacks.onError("当前环境不支持流式分析，请更换浏览器后重试");

    return;

  }



  const decoder = new TextDecoder();

  let buffer = "";

  let finished = false;



  const wrapped: ResearchStreamCallbacks = {

    onStep: callbacks.onStep,

    onComplete: (r) => {

      finished = true;

      callbacks.onComplete(r);

    },

    onError: (m) => {

      finished = true;

      callbacks.onError(m);

    },

  };



  try {

    while (true) {

      if (signal?.aborted) {

        return;

      }

      const { done, value } = await reader.read();

      if (done) break;

      buffer += decoder.decode(value, { stream: true });



      const lines = buffer.split("\n");

      buffer = lines.pop() ?? "";

      for (const line of lines) {

        handleStreamLine(line, wrapped);

        if (finished) break;

      }

      if (finished) break;

    }



    if (!finished && buffer.trim()) {

      handleStreamLine(buffer, wrapped);

    }



    if (!finished) {

      callbacks.onError("分析未完成，请重试");

    }

  } finally {

    try {

      await reader.cancel();

    } catch {

      /* 连接已关闭 */

    }

  }

}



export async function runResearch(

  direction: string,

  maxPapers = 15

): Promise<ResearchResponse> {

  let res: Response;

  try {

    res = await fetch("/api/research", {

      method: "POST",

      headers: { "Content-Type": "application/json" },

      body: JSON.stringify({ direction, max_papers: maxPapers }),

    });

  } catch {

    throw new Error(NETWORK_ERROR);

  }

  if (!res.ok) {

    const err = await res.json().catch(() => ({ detail: res.statusText }));

    throw new Error(formatErrorMessage(err.detail || "请求失败"));

  }

  return res.json();

}


