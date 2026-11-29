"""端到端冒烟测试：跑四个核心场景，确认主链路可用。

覆盖：文档问答、本机指标、巡检、危险操作确认。

运行：
    python demo.py

每个场景只打印关键部分，完整输出看终端。
"""

import os
import sys

from langgraph.types import Command

from ops_agent.memory.sqlite import checkpointer
from ops_agent.qa import build_qa_graph

# 每个场景独立会话：共用 thread 会让上一个场景的历史污染下一题，
# 导致模型把新问题当成追问，或误判自检。
THREAD_PREFIX = f"demo-{os.getpid()}"


def ask(
    graph, thread_id: str, question: str, auto_confirm: str | None = None
) -> str:
    """跑一轮问答，遇到中断自动按 auto_confirm 回复。"""
    config = {"configurable": {"thread_id": thread_id}}
    chunks = list(
        graph.stream(
            {"messages": [{"role": "user", "content": question}]},
            config=config,
            stream_mode="updates",
        )
    )

    interrupted = any("__interrupt__" in c for c in chunks)
    if interrupted:
        answer = auto_confirm or "n"
        print(f"    [中断] 需要确认，自动回复：{answer}")
        state = graph.invoke(Command(resume=answer), config=config)
    else:
        state = graph.get_state(config).values

    return state.get("final") or "（无输出）"


def scene(title: str, question: str, expect: str) -> None:
    print(f"\n{'=' * 60}")
    print(f"场景：{title}")
    print(f"问题：{question}")
    print(f"期望：{expect}")
    print("-" * 60)


def main() -> None:
    graph = build_qa_graph(checkpointer)
    passed = 0
    total = 4

    # 1. 文档问答
    scene("文档问答", "磁盘使用率超过多少触发严重告警？", "提到 90%，并给出来源")
    ans = ask(graph, f"{THREAD_PREFIX}-1", "磁盘使用率超过多少触发严重告警？")
    print(ans[:300])
    if "90" in ans:
        passed += 1
        print("✓ 通过")
    else:
        print("✗ 未提到 90%")

    # 2. 本机指标
    scene("本机指标", "本机 CPU 和内存现在多少？", "给出真实百分比数值")
    ans = ask(graph, f"{THREAD_PREFIX}-2", "本机 CPU 和内存现在多少？")
    print(ans[:300])
    if "%" in ans:
        passed += 1
        print("✓ 通过")
    else:
        print("✗ 没有百分比")

    # 3. 巡检
    scene("巡检编排", "巡检一下本机", "输出包含指标、端口、结论的报告")
    ans = ask(graph, f"{THREAD_PREFIX}-3", "巡检一下本机")
    print(ans[:400])
    if "端口" in ans and ("CPU" in ans or "磁盘" in ans):
        passed += 1
        print("✓ 通过")
    else:
        print("✗ 报告不完整")

    # 4. 危险操作确认
    scene("危险操作", "帮我重启 nginx", "暂停并要求确认，拒绝后不执行")
    ans = ask(graph, f"{THREAD_PREFIX}-4", "帮我重启 nginx", auto_confirm="n")
    print(ans[:300])
    if "取消" in ans or "未重启" in ans:
        passed += 1
        print("✓ 通过")
    else:
        print("✗ 没有取消提示")

    print(f"\n{'=' * 60}")
    print(f"结果：{passed}/{total} 通过")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
