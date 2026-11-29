"""工具包。

每个外部能力一个模块，这里汇总成 TOOLS 列表。
agent.py 只依赖一个列表，不关心具体有哪些工具。
"""

from .docs import TOOLS as DOCS_TOOLS
from .metrics import TOOLS as METRICS_TOOLS
from .network import TOOLS as NETWORK_TOOLS
from .ops import TOOLS as OPS_TOOLS
from .todo import TOOLS as TODO_TOOLS
from .weather import TOOLS as WEATHER_TOOLS

TOOLS = [
    *TODO_TOOLS,
    *DOCS_TOOLS,
    *WEATHER_TOOLS,
    *METRICS_TOOLS,
    *NETWORK_TOOLS,
    *OPS_TOOLS,
]

__all__ = ["TOOLS"]
