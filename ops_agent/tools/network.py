"""网络工具：ping 和 TCP 端口探测。

ping 依赖 ICMP，部分云主机/沙箱会禁用；check_port 走 TCP，更通用。
"""

import platform
import socket
import subprocess

from langchain_core.tools import tool


@tool
def ping_host(host: str, count: int = 4) -> str:
    """ping 指定主机，检查网络连通性。host 只填域名或 IP，count 是次数（1-10）。"""
    # 最小校验：只允许域名/IP 常见字符
    if not host or any(ch in host for ch in " ;|&`$><\n\t"):
        return "主机名不合法，只能是域名或 IP。"

    count = max(1, min(int(count), 10))
    is_win = platform.system().lower() == "windows"
    cmd = ["ping", "-n" if is_win else "-c", str(count), host]

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=15,
            text=True,
            encoding="gbk" if is_win else "utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return f"ping {host} 超时（15 秒）。"
    except FileNotFoundError:
        return "系统没有 ping 命令。"

    if proc.returncode != 0:
        return f"ping {host} 失败，返回码 {proc.returncode}。"

    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return f"ping {host} 成功：\n" + "\n".join(lines[-2:])


@tool
def check_port(host: str, port: int = 443) -> str:
    """检查主机端口是否可连接（TCP）。用户问网站或服务是否可达时使用。"""
    try:
        with socket.create_connection((host, int(port)), timeout=5):
            return f"{host}:{port} 可连接。"
    except Exception as e:
        return f"{host}:{port} 不可连接：{type(e).__name__}"


TOOLS = [ping_host, check_port]
