"""本机指标工具：CPU、内存、磁盘。只读，安全。"""

import os

import psutil
from langchain_core.tools import tool


@tool
def get_metrics() -> str:
    """查询本机的 CPU、内存、磁盘使用率。用户问服务器或电脑当前状态时使用。"""
    # interval=0.5：采样半秒，避免拿到瞬时毛刺
    cpu = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage(os.path.abspath(os.sep))

    return (
        f"CPU 使用率: {cpu:.1f}%\n"
        f"内存: {mem.percent:.1f}% "
        f"({mem.used / 1024**3:.1f}G / {mem.total / 1024**3:.1f}G)\n"
        f"磁盘: {disk.percent:.1f}% "
        f"({disk.used / 1024**3:.1f}G / {disk.total / 1024**3:.1f}G)"
    )


TOOLS = [get_metrics]
