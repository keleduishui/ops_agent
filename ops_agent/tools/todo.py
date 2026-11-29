"""待办工具：增、查、完成、删除。

这一层是纯 Python 逻辑，不依赖 LLM，所以可以单独测试（见 tests/test_todo.py）。
"""

import json
from pathlib import Path

from langchain_core.tools import tool

from ..config import settings

DB: Path = settings.data_dir / "todos.json"


def _load() -> list[dict]:
    if DB.exists():
        return json.loads(DB.read_text(encoding="utf-8"))
    return []


def _save(items: list[dict]) -> None:
    DB.parent.mkdir(parents=True, exist_ok=True)
    DB.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

@tool
def update_todo(todo_id: int, text: str) -> str:
    """修改指定编号的待办内容。todo_id 是编号，text 是新内容。"""
    items = _load()
    for i in items:
        if i["id"] == todo_id:
            i["text"] = text
            _save(items)
            return f"已把待办 #{todo_id} 改为：{text}"
    return f"没有找到编号为 {todo_id} 的待办。"

@tool
def add_todo(text: str) -> str:
    """添加一条待办事项。text 是要记的事情内容。"""
    items = _load()
    new_id = max((i["id"] for i in items), default=0) + 1
    items.append({"id": new_id, "text": text, "done": False})
    _save(items)
    return f"已添加待办 #{new_id}：{text}"


@tool
def list_todos() -> str:
    """查看当前所有待办事项，包括编号和完成状态。"""
    items = _load()
    if not items:
        return "当前没有待办事项。"
    lines = []
    for i in items:
        mark = "x" if i["done"] else " "
        lines.append(f"#{i['id']} [{mark}] {i['text']}")
    return "\n".join(lines)


@tool
def complete_todo(todo_id: int) -> str:
    """把指定编号的待办标记为已完成。todo_id 是待办编号。"""
    items = _load()
    for i in items:
        if i["id"] == todo_id:
            if i["done"]:
                return f"待办 #{todo_id} 本来就是完成的。"
            i["done"] = True
            _save(items)
            return f"已完成待办 #{todo_id}：{i['text']}"
    return f"没有找到编号为 {todo_id} 的待办。"


@tool
def delete_todo(todo_id: int) -> str:
    """删除指定编号的待办事项。todo_id 是待办编号。"""
    items = _load()
    for idx, i in enumerate(items):
        if i["id"] == todo_id:
            removed = items.pop(idx)
            _save(items)
            return f"已删除待办 #{todo_id}：{removed['text']}"
    return f"没有找到编号为 {todo_id} 的待办。"


# 注册给 agent 的工具清单
TOOLS = [update_todo,add_todo, list_todos, complete_todo, delete_todo]
