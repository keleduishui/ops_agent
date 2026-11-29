"""RAG 检索工具：让 agent 查运维手册。

工具层只做三件事：接参数、调 store、把结果转成字符串。
真正的检索逻辑在 rag/store.py。
"""

from langchain_core.tools import tool

from ..rag.store import get_store


# 相似度低于这个值，认为是无关内容
MIN_SCORE = 0.55


@tool
def search_runbook(query: str) -> str:
    """检索本地文档库。当问题可能需要参考用户上传的文档时使用，不限于任何领域。
    query 用问题的核心关键词，例如"磁盘满 处理"、"学制 授予学位"。
    """
    try:
        hits = get_store().search(query, k=4)
    except Exception as e:
        # 工具出错返回字符串，别让整个 agent 崩
        return f"知识库暂时不可用：{type(e).__name__}: {e}"

    if not hits:
        return "资料中没有找到相关内容。请直接告诉用户资料中没有，不要补充通用知识。"

    # 过滤低分噪音：全部低于阈值时直接判定为没找到
    relevant = [h for h in hits if h.score >= MIN_SCORE]
    if not relevant:
        return (
            "资料中没有找到相关内容。请直接告诉用户资料中没有，"
            "不要补充通用知识或自己的推测。"
        )

    lines = []
    for i, h in enumerate(relevant, 1):
        lines.append(f"[{i}] 来源={h.source} 相似度={h.score:.3f}\n{h.text}")
    return "\n\n".join(lines)


TOOLS = [search_runbook]
