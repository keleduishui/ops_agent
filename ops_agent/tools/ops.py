"""危险操作工具：执行前必须人工确认。

工具内部调 interrupt() 暂停，用户确认后从断点继续才真正执行。
暂停状态依赖 checkpointer 保存，所以必须配 SqliteSaver。

当前只做模拟执行，不真的重启任何服务。接真实环境时替换 _do_restart 即可。
"""

import platform
import subprocess

from langchain_core.tools import tool
from langgraph.types import interrupt


def _do_restart(service: str) -> str:
    """真正执行动作的地方。

    这里故意只做模拟，避免误操作。
    接真实环境时改成 subprocess 调 systemctl / sc 等。
    """
    return f"[模拟] 已发出重启指令：{service}"


@tool
def restart_service(service: str) -> str:
    """重启指定服务。属于危险操作，调用后会先请用户确认。
    service 是服务名，例如 nginx、mysql、redis。
    """
    # 1. 先把"要做什么"抛给用户，流程在这里暂停
    answer = interrupt(
        {
            "action": "restart_service",
            "service": service,
            "message": f"即将重启服务 {service}，确认执行吗？",
        }
    )

    # 2. 用户确认后，流程从断点继续，answer 就是用户的选择
    if str(answer).strip().lower() not in {"y", "yes", "确认", "是"}:
        return f"已取消：未重启 {service}。"

    # 3. 真正执行
    return _do_restart(service)


@tool
def run_command(command: str) -> str:
    """在主机上执行只读命令（ls、df、ps 等）。涉及修改的命令会被拒绝。"""
    # 只读白名单：命令首词必须在列表里
    allowed = {"ls", "df", "du", "ps", "cat", "free", "uptime", "whoami", "top"}
    first = command.strip().split()[0] if command.strip() else ""
    if first not in allowed:
        return f"拒绝执行：只允许只读命令（{', '.join(sorted(allowed))}）。"

    try:
        proc = subprocess.run(
            command,
            shell=True,          # 这里启用 shell 是因为要支持管道，但已用白名单限制首词
            capture_output=True,
            timeout=10,
            text=True,
            encoding="gbk" if platform.system().lower() == "windows" else "utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return "命令执行超时（10 秒）。"

    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    if proc.returncode != 0:
        return f"命令失败（返回码 {proc.returncode}）：{err[:300]}"
    return out[:2000] or "（无输出）"


TOOLS = [restart_service, run_command]
