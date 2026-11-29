"""LLM 评分器：用第二个模型判断回答是否合格。

不用字符串匹配，因为模型换个说法就会判错（"90%" 写成 "九成"），
开放式问题也没有固定关键词。

代价是每条多一次模型调用，且评分本身可能出错，所以要求输出理由便于复核。
"""

import json

from langchain_openai import ChatOpenAI

from ops_agent.config import settings

JUDGE_PROMPT = """你是严格的评测员。根据【期望】判断【回答】是否合格。

【期望】
{expect}

【回答】
{reply}

判断标准：
1. 事实正确，与期望一致
2. 对于"资料中没有"类期望，回答必须明确表示没有找到，且没有补充无关内容
3. 不要因为措辞不同而判错，看语义是否一致
4. 回答明显在编造或答非所问，判为不合格

只输出 JSON，不要其他内容：
{{"passed": true 或 false, "reason": "一句话说明理由"}}
"""


def _judge_llm() -> ChatOpenAI:
    # 用项目配置，而不是 os.environ：
    # .env 里的 key 只有 pydantic-settings 读得到，openai 直接读环境变量会拿不到
    return ChatOpenAI(
        model=settings.ops_model,
        base_url=settings.ops_base_url,
        api_key=settings.deepseek_api_key,
        temperature=0,
    )


def judge(reply: str, expect: str) -> tuple[bool, str]:
    """返回 (是否通过, 理由)。解析失败时按不通过处理，避免误判为合格。"""
    llm = _judge_llm()
    msg = JUDGE_PROMPT.format(expect=expect, reply=reply)

    try:
        out = llm.invoke(msg).content.strip()
        # 模型可能包了 ```json 代码块，去掉
        if out.startswith("```"):
            out = out.split("```")[1]
            if out.startswith("json"):
                out = out[4:]
        data = json.loads(out)
        return bool(data.get("passed")), str(data.get("reason", ""))
    except Exception as e:
        return False, f"评分解析失败：{type(e).__name__}"
