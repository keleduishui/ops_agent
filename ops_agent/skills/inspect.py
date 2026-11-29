"""巡检编排：把多个检查按固定顺序组合成一个动作。

流程写死在代码里，模型只决定"要不要巡检"，不负责"怎么巡检"——
避免顺序不稳、多次往返、报告格式不统一。
"""

import os
import socket
from datetime import datetime

import psutil
from langchain_core.tools import tool

from ..rag.store import get_store

COMMON_PORTS = [80, 443, 22, 3306, 6379]


def _collect_metrics() -> dict:
    return {
        "cpu": psutil.cpu_percent(interval=0.5),
        "mem": psutil.virtual_memory().percent,
        "disk": psutil.disk_usage(os.path.abspath(os.sep)).percent,
    }


def _port_status(host: str, port: int) -> str:
    try:
        with socket.create_connection((host, port), timeout=2):
            return "开放"
    except socket.timeout:
        return "超时"
    except ConnectionRefusedError:
        return "拒绝"
    except socket.gaierror:
        return "域名解析失败"
    except Exception as e:
        return type(e).__name__


def _find_runbook(keywords: str) -> str:
    """查手册，只取第一条，避免报告过长。"""
    try:
        hits = get_store().search(keywords, k=1, log=False)
    except Exception:
        return ""
    if not hits:
        return ""
    h = hits[0]
    head = "\n".join(h.text.strip().splitlines()[:6])
    return f"（参考 {h.source}，相似度 {h.score:.2f}）\n{head}"


@tool
def inspect_host(host: str = "127.0.0.1") -> str:
    """执行一次主机巡检，返回结构化报告：资源指标、端口状态、异常项和处置建议。
    用户说"巡检""检查一下机器""看看有没有问题"时使用。host 是要检查的主机，默认本机。
    """
    lines = [
        f"# 巡检报告：{host}",
        f"时间：{datetime.now():%Y-%m-%d %H:%M}",
        "",
    ]

    m = _collect_metrics()
    lines += [
        "## 资源指标",
        f"- CPU：{m['cpu']:.1f}%",
        f"- 内存：{m['mem']:.1f}%",
        f"- 磁盘：{m['disk']:.1f}%",
        "",
    ]

    issues = []
    if m["cpu"] > 85:
        issues.append(("CPU 过高", "CPU 高负载 排查"))
    if m["mem"] > 90:
        issues.append(("内存过高", "内存 告警"))
    if m["disk"] > 80:
        issues.append(("磁盘偏高", "磁盘 清理 处理"))

    lines.append("## 端口检查")
    port_results = {}
    for port in COMMON_PORTS:
        status = _port_status(host, port)
        port_results[port] = status
        lines.append(f"- {port}：{status}")

    # 端口超时也算异常：本机检查时超时通常意味着服务没起或被防火墙拦
    timeouts = [p for p, s in port_results.items() if s in ("超时", "域名解析失败")]
    if timeouts:
        issues.append(
            (f"端口无响应：{', '.join(map(str, timeouts))}", "服务不可用 处理")
        )

    lines.append("")
    if issues:
        lines.append("## 发现的问题")
        for name, kw in issues:
            lines.append(f"### {name}")
            ref = _find_runbook(kw)
            lines.append(ref if ref else "手册中未找到相关处置方案。")
            lines.append("")
    else:
        lines += ["## 结论", "各项指标正常，未发现异常。"]

    return "\n".join(lines)


TOOLS = [inspect_host]
