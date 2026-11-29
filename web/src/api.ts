/**
 * 后端接口封装。
 *
 * 两个关键点：
 * 1. 用 fetch + ReadableStream 读 SSE，而不是 EventSource
 *    因为 EventSource 只支持 GET，我们的接口是 POST
 * 2. thread_id 存 localStorage，刷新页面还能接着聊
 */

// 开发时走 Vite 代理（vite.config.ts 里配的），生产环境可以改成完整地址
const API_BASE = import.meta.env.VITE_API_BASE ?? "";

export interface StreamEvent {
  type: "start" | "progress" | "final" | "error" | "interrupt";
  thread_id?: string;
  node?: string;
  verdict?: string;
  answer?: string;
  message?: string;
  payload?: unknown;
}

export function getThreadId(): string {
  const key = "ops-agent-thread";
  let id = localStorage.getItem(key);
  if (!id) {
    id = `web-${Date.now()}`;
    localStorage.setItem(key, id);
  }
  return id;
}

export function newThreadId(): string {
  const id = `web-${Date.now()}`;
  localStorage.setItem("ops-agent-thread", id);
  return id;
}

/**
 * 流式问答。
 *
 * 服务端返回 SSE 格式：
 *   data: {"type":"final","answer":"..."}\n\n
 *
 * 这里手动按行切分解析，因为 POST 不能直接用 EventSource。
 */
export async function streamChat(
  message: string,
  threadId: string,
  onEvent: (e: StreamEvent) => void,
): Promise<void> {
  const resp = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, thread_id: threadId }),
  });

  if (!resp.ok) {
    throw new Error(`HTTP ${resp.status}`);
  }
  if (!resp.body) {
    throw new Error("响应没有 body");
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    // SSE 以空行分隔事件
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";

    for (const part of parts) {
      const line = part.trim();
      if (!line.startsWith("data:")) continue;
      const json = line.slice(5).trim();
      if (!json) continue;
      try {
        onEvent(JSON.parse(json) as StreamEvent);
      } catch {
        // 单条解析失败不影响后续
      }
    }
  }
}
