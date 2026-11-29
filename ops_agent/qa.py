"""带自检的问答 graph。

用 StateGraph 而不是普通函数串联，是因为 interrupt() 只能在 graph 节点内调用，
普通函数里会报 "Called get_config outside of a runnable context"。

图结构：
    agent_node —— 跑 agent，生成回答
        ↓
    guard_node —— 自检：回答是否被检索资料支持
        ↓
    review_node —— 未通过时 interrupt 暂停，由人裁决
        ↓
    END

如果自检通过，guard_node 直接走到 END，不进入 review_node。
"""

from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import interrupt

from .agent import build_agent
from .guard import check_answer


class QAState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    verdict: str
    reason: str
    final: str


def _is_refusal(text: str) -> bool:
    """回答本身就是在说"没有找到"，不需要核查有没有依据。

    这类回答没有事实内容可核，硬核只会误判。
    """
    markers = ("没有找到", "未找到", "没有相关", "资料中没有", "无法回答")
    return any(m in text for m in markers)


# 只有这些工具返回的是"文档内容"，才需要做依据核查。
# 指标、端口、天气、巡检返回的是实时数据，拿文档依据去核对必然误判。
DOC_TOOLS = {"search_runbook"}


def build_qa_graph(checkpointer=None):
    """返回编译好的图。checkpointer 必须传，否则 interrupt 无法恢复。"""
    inner = build_agent()  # 内层 agent，带工具

    def agent_node(state: QAState) -> dict:
        result = inner.invoke({"messages": state["messages"]})
        return {"messages": result["messages"]}

    def guard_node(state: QAState) -> dict:
        msgs = state["messages"]
        reply = msgs[-1].content or ""

        # 只收集文档检索工具的返回结果作为核查依据
        doc_chunks = []
        called_tools = set()
        for m in msgs:
            for tc in getattr(m, "tool_calls", None) or []:
                called_tools.add(tc["name"])
            if (
                type(m).__name__ == "ToolMessage"
                and getattr(m, "name", "") in DOC_TOOLS
            ):
                doc_chunks.append(str(m.content))

        # 本轮没调文档检索，或调了其他工具：不核查
        if not doc_chunks:
            return {"verdict": "skipped", "reason": "本轮没有文档检索结果"}

        # 拒答类回答直接放行
        if _is_refusal(reply):
            return {"verdict": "skipped", "reason": "回答为拒答，无需核查"}

        verdict, reason = check_answer(reply, "\n\n".join(doc_chunks))
        return {"verdict": verdict, "reason": reason}

    def review_node(state: QAState) -> dict:
        reply = state["messages"][-1].content or ""

        decision = interrupt(
            {
                "type": "answer_review",
                "verdict": state["verdict"],
                "reason": state["reason"],
                "answer": reply,
                "message": f"回答未通过自检（{state['verdict']}）：{state['reason']}",
            }
        )

        if str(decision).strip().lower() in {"accept", "a", "y", "采纳"}:
            return {"final": reply}

        return {
            "final": "这条回答未通过资料核对，已弃用。请换个问法，或补充相关文档。"
        }

    def route(state: QAState) -> str:
        # supported 或 skipped 直接结束；其余进人工裁决
        return "end" if state["verdict"] in {"supported", "skipped"} else "review"

    def finalize(state: QAState) -> dict:
        # 通过的场景，final 直接取最后一条消息
        return {"final": state["messages"][-1].content or ""}

    g = StateGraph(QAState)
    g.add_node("agent", agent_node)
    g.add_node("guard", guard_node)
    g.add_node("review", review_node)
    g.add_node("finalize", finalize)

    g.set_entry_point("agent")
    g.add_edge("agent", "guard")
    g.add_conditional_edges("guard", route, {"end": "finalize", "review": "review"})
    g.add_edge("review", END)
    g.add_edge("finalize", END)

    return g.compile(checkpointer=checkpointer)
