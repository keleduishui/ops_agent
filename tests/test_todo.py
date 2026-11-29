"""工具层测试：不调用 LLM，纯逻辑验证。

运行：python -m pytest -q
"""

import uuid
from pathlib import Path

import pytest

from ops_agent.tools import todo

# 不用 pytest 的 tmp_path：它每次会清空 basetemp 目录，
# 而工作区有删除保护。这里改成唯一文件名，互不干扰。
TEST_DIR = Path(__file__).parent / "_tmp"


@pytest.fixture(autouse=True)
def temp_db(monkeypatch):
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    db = TEST_DIR / f"todos_{uuid.uuid4().hex}.json"
    monkeypatch.setattr(todo, "DB", db)
    yield
    try:
        db.unlink(missing_ok=True)
    except OSError:
        pass


def test_add_then_list():
    todo.add_todo.invoke({"text": "检查磁盘"})
    todo.add_todo.invoke({"text": "提交周报"})

    out = todo.list_todos.invoke({})
    assert "检查磁盘" in out
    assert "提交周报" in out
    assert "#1" in out and "#2" in out


def test_complete():
    todo.add_todo.invoke({"text": "检查磁盘"})
    msg = todo.complete_todo.invoke({"todo_id": 1})
    assert "已完成" in msg

    out = todo.list_todos.invoke({})
    assert "[x]" in out


def test_delete():
    todo.add_todo.invoke({"text": "检查磁盘"})
    msg = todo.delete_todo.invoke({"todo_id": 1})
    assert "已删除" in msg

    out = todo.list_todos.invoke({})
    assert "当前没有待办" in out


def test_delete_missing_id():
    msg = todo.delete_todo.invoke({"todo_id": 99})
    assert "没有找到" in msg
