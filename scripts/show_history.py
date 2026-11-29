"""查看 cli 会话的对话历史"""

from ops_agent.agent import build_agent

agent = build_agent()
config = {"configurable": {"thread_id": "cli"}}
state = agent.get_state(config)

for m in state.values.get("messages", []):
    print(f"[{type(m).__name__}] {getattr(m, 'content', '')}")