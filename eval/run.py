"""评测脚本：跑完整题目集，用 LLM 评分，输出准确率。

用法：
    python -m eval.run
    python -m eval.run --limit 5        # 只跑前 5 条
    python -m eval.run --kind rag       # 只测某一类
    python -m eval.run --no-judge       # 只跑不评分（省 token）

三类题各测一种能力：
    rag      —— 文档里有，能不能答对
    tool     —— 该调工具时有没有调
    refusal  —— 文档里没有，会不会编造
"""

import argparse
import json
import sys
from pathlib import Path

from langgraph.types import Command

from ops_agent.memory.sqlite import checkpointer
from ops_agent.qa import build_qa_graph

from .judge import judge

HERE = Path(__file__).parent
QUESTIONS = HERE / "questions.jsonl"


def load_questions(kind: str | None = None) -> list[dict]:
    rows = []
    for line in QUESTIONS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    if kind:
        rows = [r for r in rows if r["kind"] == kind]
    return rows


def run_agent(agent, q: dict) -> tuple[str, list[str]]:
    """跑一条问题，返回 (回答, 调用的工具名列表)。

    每条题用独立 thread，且带上时间戳后缀：
    否则反复跑评测时，模型会看到上次的历史，说"你又问了第 N 次"。
    """
    import time
    import uuid

    # 用毫秒 + 随机后缀，避免同一秒内重跑时撞上旧历史
    thread = f"eval-{q['id']}-{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}"
    config = {"configurable": {"thread_id": thread}}
    chunks = list(
        agent.stream(
            {"messages": [{"role": "user", "content": q["q"]}]},
            config=config,
            stream_mode="updates",
        )
    )

    interrupted = any("__interrupt__" in c for c in chunks)
    if interrupted:
        # qa 图的 review 节点中断后，需要 resume 才能拿到 final
        state = agent.invoke(Command(resume=q.get("auto_confirm", "n")), config=config)
        final = state.get("final") or ""
        msgs = state["messages"]
    else:
        vals = agent.get_state(config).values
        final = vals.get("final") or ""
        msgs = vals["messages"]

    # 优先用 final（qa 图产出），没有就退回最后一条消息
    reply = final or ((msgs[-1].content or "") if msgs else "")
    tools = [
        tc["name"]
        for m in msgs
        for tc in (getattr(m, "tool_calls", None) or [])
    ]
    return reply, tools


def main() -> None:
    parser = argparse.ArgumentParser(description="跑评测集")
    parser.add_argument("--limit", type=int, help="只跑前 N 条")
    parser.add_argument("--kind", choices=["rag", "tool", "refusal"])
    parser.add_argument("--no-judge", action="store_true", help="不调评分模型")
    args = parser.parse_args()

    questions = load_questions(args.kind)
    if args.limit:
        questions = questions[: args.limit]

    graph = build_qa_graph(checkpointer)
    results = []

    for i, q in enumerate(questions, 1):
        # 实时输出进度，避免看起来卡死
        print(f"[{i}/{len(questions)}] #{q['id']} {q['q'][:28]}", flush=True)
        reply, tools = run_agent(graph, q)

        # 工具类先检查有没有调对工具，再让模型判断回答质量
        tool_ok = True
        tool_note = ""
        if q["kind"] == "tool":
            tool_ok = q["expect_tool"] in tools
            if not tool_ok:
                tool_note = f"未调用 {q['expect_tool']}，实际 {tools or '无'}"

        if args.no_judge:
            passed, reason = tool_ok, tool_note or "未评分"
        elif not tool_ok:
            passed, reason = False, tool_note
        else:
            passed, reason = judge(reply, q["expect"])

        results.append(
            {
                "id": q["id"],
                "kind": q["kind"],
                "q": q["q"],
                "passed": passed,
                "reason": reason,
                "tools": tools,
                "reply": reply[:300],
            }
        )

        mark = "✓" if passed else "✗"
        print(f"    {mark} passed={passed} tools={tools} reason={reason[:60]}", flush=True)

    total = len(results)
    ok = sum(1 for r in results if r["passed"])
    print("\n" + "=" * 50)
    print(f"总准确率：{ok}/{total} = {ok / total * 100:.1f}%")

    for kind in ("rag", "tool", "refusal"):
        sub = [r for r in results if r["kind"] == kind]
        if sub:
            s = sum(1 for r in sub if r["passed"])
            print(f"  {kind:8}: {s}/{len(sub)} = {s / len(sub) * 100:.1f}%")

    failed = [r for r in results if not r["passed"]]
    if failed:
        print("\n失败案例：")
        for r in failed:
            print(f"- #{r['id']} {r['q']}")
            print(f"  评分理由：{r['reason']}")
            print(f"  回答：{r['reply'][:120]}")

    out = HERE / "last_result.json"
    out.write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n详细结果：{out}")


if __name__ == "__main__":
    main()
