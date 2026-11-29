"""FastAPI 接口层。

职责：把 HTTP 请求转成 agent 调用，把结果转成 JSON / SSE。
不写业务逻辑，业务逻辑在 qa.py 和 agent.py。
"""

import json
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..memory.sqlite import checkpointer
from ..qa import build_qa_graph
from ..rate_limit import check_rate_limit

app = FastAPI(title="ops-agent", version="0.1.0")

# 开发时前端在 5173，需要放行；上线后改成真实域名
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 图编译一次，全局复用。
# 每次请求都重新 build 会导致连接泄漏。
_graph = build_qa_graph(checkpointer)


class ChatRequest(BaseModel):
    message: str = Field(..., description="用户问题", min_length=1)
    thread_id: str = Field("default", description="会话 ID，不同 ID 互不影响")
    use_guard: bool = Field(True, description="是否启用回答自检")


class ChatResponse(BaseModel):
    answer: str
    thread_id: str
    verdict: str | None = None
    reason: str | None = None


@app.get("/health")
def health() -> dict:
    """健康检查。负载均衡和监控会定期调它。"""
    return {"status": "ok", "service": "ops-agent"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, request: Request) -> ChatResponse:
    """普通问答：跑完再返回。适合脚本调用，不适合实时对话。"""
    # 限流：按会话 ID 算，每分钟 20 次
    ok, remaining = check_rate_limit(f"chat:{req.thread_id}", limit=20, window=60)
    if not ok:
        raise HTTPException(
            status_code=429,
            detail="请求过于频繁，请稍后再试",
            headers={"X-RateLimit-Remaining": "0"},
        )
    config = {"configurable": {"thread_id": req.thread_id}}

    try:
        state = _graph.invoke(
            {"messages": [{"role": "user", "content": req.message}]},
            config=config,
        )
    except Exception as e:
        # 不要把内部堆栈直接抛给调用方
        raise HTTPException(status_code=500, detail=f"处理失败：{type(e).__name__}")

    return ChatResponse(
        answer=state.get("final") or "（无输出）",
        thread_id=req.thread_id,
        verdict=state.get("verdict"),
        reason=state.get("reason"),
    )


@app.post("/chat/stream")
def chat_stream(req: ChatRequest):
    """流式问答：用 SSE 逐块推送。

    用 SSE 而不是 WebSocket：单向推送够用，浏览器原生支持 EventSource，
    断线也能自动重连。
    """
    # 流式接口单独限流，额度更紧：每次流式都会消耗较多 token
    ok, _ = check_rate_limit(f"stream:{req.thread_id}", limit=15, window=60)
    if not ok:
        def limited():
            yield _sse({"type": "error", "message": "请求过于频繁，请稍后再试"})

        return StreamingResponse(limited(), media_type="text/event-stream")

    config = {"configurable": {"thread_id": req.thread_id}}

    def event_gen():
        try:
            # 先推送一条开始信号，让前端知道连接建立
            yield _sse({"type": "start", "thread_id": req.thread_id})

            for chunk in _graph.stream(
                {"messages": [{"role": "user", "content": req.message}]},
                config=config,
                stream_mode="updates",
            ):
                # 有节点产出就推一条进度
                for node, payload in chunk.items():
                    if node == "__interrupt__":
                        yield _sse(
                            {"type": "interrupt", "payload": _jsonable(payload)}
                        )
                        continue
                    if node == "agent":
                        yield _sse({"type": "progress", "node": "agent"})
                    elif node == "guard":
                        verdict = (payload or {}).get("verdict", "")
                        yield _sse(
                            {"type": "progress", "node": "guard", "verdict": verdict}
                        )

            state = _graph.get_state(config).values
            yield _sse(
                {
                    "type": "final",
                    "answer": state.get("final") or "",
                    "verdict": state.get("verdict"),
                }
            )
        except Exception as e:
            yield _sse({"type": "error", "message": f"{type(e).__name__}: {e}"})

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # 让 Nginx 不要缓冲
        },
    )


@app.get("/threads/{thread_id}")
def get_thread(thread_id: str) -> dict:
    """查某个会话的历史消息。调试用。"""
    config = {"configurable": {"thread_id": thread_id}}
    state = _graph.get_state(config)
    msgs = (state.values or {}).get("messages", [])

    return {
        "thread_id": thread_id,
        "count": len(msgs),
        "messages": [
            {"role": type(m).__name__, "content": str(getattr(m, "content", ""))[:500]}
            for m in msgs
        ],
    }


def _sse(data: dict) -> str:
    """SSE 格式：data: <json>\n\n"""
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def _jsonable(obj: Any) -> Any:
    """中断对象里有自定义类，转成可序列化的结构。"""
    try:
        return [
            {"value": _jsonable(it.value)} for it in obj  # type: ignore[union-attr]
        ]
    except TypeError:
        return str(obj)
