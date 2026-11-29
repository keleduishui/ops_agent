"""项目入口：python -m ops_agent

默认使用带自检的问答流程（qa graph）：
    生成回答 → 检查是否被资料支持 → 未通过则暂停，人工裁决

参数：
    --ask       单次提问
    --thread    会话 ID
    -v          显示工具调用
    --no-guard  跳过自检，直接用普通 agent（调试用）
"""

import argparse

from langgraph.types import Command

from .agent import build_agent
from .memory.sqlite import checkpointer
from .qa import build_qa_graph


def _print_interrupt(value: dict) -> str:
    """打印待裁决信息，等用户输入。"""
    print(f"\n[需要裁决] {value.get('message', '')}")
    answer = str(value.get("answer", ""))
    print(f"候选回答：{answer[:300]}")
    try:
        choice = input("采纳这条回答？(y=采纳 / 其他=弃用) ").strip()
    except (EOFError, KeyboardInterrupt):
        choice = "n"
    return "accept" if choice.lower() in {"y", "yes", "采纳"} else "reject"


def _run_graph(graph, config, text, verbose):
    chunks = list(
        graph.stream(
            {"messages": [{"role": "user", "content": text}]},
            config=config,
            stream_mode="updates",
        )
    )

    pending = None
    for c in chunks:
        if "__interrupt__" in c:
            for it in c["__interrupt__"]:
                pending = it.value
                if pending.get("action") == "restart_service":
                    # 危险操作确认，走原来的 y/N
                    print(f"\n[需要确认] {pending.get('message')}")
                    try:
                        ans = input("确认执行？(y/N) ").strip() or "n"
                    except (EOFError, KeyboardInterrupt):
                        ans = "n"
                    graph.invoke(Command(resume=ans), config=config)
                    pending = None
                else:
                    ans = _print_interrupt(pending)
                    state = graph.invoke(Command(resume=ans), config=config)
                    pending = None

    if pending is None:
        state = graph.get_state(config).values

    if verbose:
        for m in state.get("messages", []):
            for tc in getattr(m, "tool_calls", None) or []:
                print(f"  [tool] {tc['name']}({tc['args']})")

    return state.get("final") or state["messages"][-1].content


def main() -> None:
    parser = argparse.ArgumentParser(description="ops-agent")
    parser.add_argument("--ask", help="单次提问；不传则交互模式")
    parser.add_argument("--thread", default="cli")
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("--no-guard", action="store_true", help="跳过回答自检")
    args = parser.parse_args()

    config = {"configurable": {"thread_id": args.thread}}

    if args.no_guard:
        agent = build_agent()
        if args.ask:
            print(agent.invoke(
                {"messages": [{"role": "user", "content": args.ask}]}, config=config
            )["messages"][-1].content)
        return

    graph = build_qa_graph(checkpointer)

    if args.ask:
        print(_run_graph(graph, config, args.ask, args.verbose))
        return

    print("输入问题，q 退出")
    while True:
        try:
            text = input("你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if text.lower() in {"q", "quit", "exit"}:
            break
        if not text:
            continue
        print("agent>", _run_graph(graph, config, text, args.verbose))


if __name__ == "__main__":
    main()
