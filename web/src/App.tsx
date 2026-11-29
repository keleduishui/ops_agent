import { useEffect, useRef, useState } from "react";
import { getThreadId, newThreadId, streamChat, type StreamEvent } from "./api";
import type { Message } from "./types";
import "./App.css";

/** 让 [1] 来源=xxx 这种标记更易读 */
function formatContent(text: string): string {
  return text.replace(/\[(\d+)\]\s*来源=/g, "[$1] 来源：");
}

function MessageBubble({ m }: { m: Message }) {
  const isUser = m.role === "user";
  const warn = m.verdict === "unsupported" || m.verdict === "uncertain";

  return (
    <div className={`msg-row ${isUser ? "right" : "left"}`}>
      <div className={`bubble ${isUser ? "user" : "bot"}`}>
        {formatContent(m.content) || (m.streaming ? "思考中…" : "")}
        {m.streaming && <span className="cursor">▌</span>}
        {warn && <div className="warn">⚠ 未通过资料核对（{m.verdict}）</div>}
      </div>
    </div>
  );
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [threadId, setThreadId] = useState(getThreadId);
  const [status, setStatus] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;

    setInput("");
    setBusy(true);
    setStatus("");

    const botId = `a-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: `u-${Date.now()}`, role: "user", content: text },
      { id: botId, role: "assistant", content: "", streaming: true },
    ]);

    const update = (patch: Partial<Message>) =>
      setMessages((prev) =>
        prev.map((m) => (m.id === botId ? { ...m, ...patch } : m)),
      );

    try {
      await streamChat(text, threadId, (e: StreamEvent) => {
        if (e.type === "progress") {
          setStatus(e.node === "guard" ? `自检：${e.verdict}` : "生成中…");
        } else if (e.type === "final") {
          update({ content: e.answer ?? "", verdict: e.verdict, streaming: false });
          setStatus("");
        } else if (e.type === "error") {
          update({ content: `出错：${e.message}`, streaming: false });
        } else if (e.type === "interrupt") {
          update({
            content: "该回答未通过自检，需要人工裁决。",
            streaming: false,
            verdict: "unsupported",
          });
        }
      });
    } catch (err) {
      update({ content: `请求失败：${String(err)}`, streaming: false });
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setThreadId(newThreadId());
    setMessages([]);
    setStatus("");
  }

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1>ops-agent</h1>
          <p className="thread">会话 {threadId.slice(-12)}</p>
        </div>
        <button onClick={reset} className="ghost">
          新会话
        </button>
      </header>

      <main className="chat">
        {messages.length === 0 && (
          <div className="empty">
            <p>试试问：</p>
            <p>磁盘使用率超过多少触发告警？</p>
            <p>本机 CPU 多少？</p>
            <p>帮我巡检一下本机</p>
          </div>
        )}
        {messages.map((m) => (
          <MessageBubble key={m.id} m={m} />
        ))}
        <div ref={bottomRef} />
      </main>

      {status && <div className="status">{status}</div>}

      <footer className="composer">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void send();
            }
          }}
          placeholder="输入问题，回车发送"
          disabled={busy}
        />
        <button onClick={() => void send()} disabled={busy || !input.trim()}>
          {busy ? "…" : "发送"}
        </button>
      </footer>
    </div>
  );
}
