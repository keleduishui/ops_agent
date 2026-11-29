"""对话历史存 SQLite。业务数据在 todos.json，这里是对话，两者独立。"""

import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

from ..config import settings

settings.data_dir.mkdir(parents=True, exist_ok=True)

# 必须 check_same_thread=False，LangGraph 可能在别的线程访问
_conn = sqlite3.connect(
    str(settings.data_dir / "checkpoints.db"), check_same_thread=False
)

# 全局单例，不要每次请求新建
checkpointer = SqliteSaver(_conn)