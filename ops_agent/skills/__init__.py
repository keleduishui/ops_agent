"""Skill 包。

Skill 和 Tool 的区别：
- Tool：一次原子操作，模型决定调不调
- Skill：一段固定流程，内部串多个检查，结果稳定可复现

巡检、日报、故障排查流程都属于 Skill。
"""

from .inspect import TOOLS as INSPECT_TOOLS

TOOLS = [*INSPECT_TOOLS]

__all__ = ["TOOLS"]
