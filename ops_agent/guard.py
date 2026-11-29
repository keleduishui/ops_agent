"""回答自检：检查生成的回答是否被检索到的文档支持。

不用 embedding 相似度判断，因为编造的回答和正确的回答往往在讲同一个话题，
向量上非常接近（实测相差约 0.03），衡量的是"像不像"而不是"对不对"。

改用第二个模型判断"回答里的每个关键说法，能否在 chunk 里找到依据"。

返回三种结果：
    supported  —— 有依据，直接用
    unsupported —— 无依据或自相矛盾，需要人工裁决
    uncertain  —— 判断不了，也交给人
"""

import json

from langchain_openai import ChatOpenAI

from .config import settings

CHECK_PROMPT = """你是事实核查员。判断【回答】是否被【资料】支持。

【资料】
{context}

【回答】
{answer}

判断标准：
1. 回答中的每个关键事实（数字、结论、命令）都必须在资料中有依据。
2. 如果回答补充了资料里没有的具体事实（数字、命令、步骤），判为 unsupported。
3. 如果答案数字与资料矛盾（比如资料写 165，回答写 172），判为 unsupported。
4. 资料本身不足以判断时，判为 uncertain。
5. 以下情况一律判为 supported：
   - 回答只是说明"资料中没有找到/没有相关内容"
   - 回答只是建议用户上传文档、换个问法
   - 回答只是在询问用户是否要用通用知识作答，但没有实际展开
6. 只做核查，不要改写回答。

只输出 JSON：
{{"verdict": "supported" 或 "unsupported" 或 "uncertain", "reason": "一句话理由"}}
"""


def _llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.ops_model,
        base_url=settings.ops_base_url,
        api_key=settings.deepseek_api_key,
        temperature=0,
    )


def check_answer(answer: str, context: str) -> tuple[str, str]:
    """返回 (verdict, reason)。解析失败按 uncertain 处理，宁可多问人一次。"""
    if not context.strip():
        return "unsupported", "没有可用的资料"

    try:
        out = _llm().invoke(CHECK_PROMPT.format(context=context, answer=answer))
        text = out.content.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        data = json.loads(text)
        verdict = data.get("verdict", "uncertain")
        if verdict not in {"supported", "unsupported", "uncertain"}:
            verdict = "uncertain"
        return verdict, str(data.get("reason", ""))
    except Exception as e:
        return "uncertain", f"自检失败：{type(e).__name__}"
