"""模型工厂。

把"用哪个模型、怎么连"隔离在这一层。
以后换 DeepSeek / OpenAI / 本地 Ollama，只改这个文件，
agent.py 和 tools/ 都不用动。
"""

from langchain_openai import ChatOpenAI

from .config import settings


def get_llm() -> ChatOpenAI:
    if not settings.deepseek_api_key:
        raise RuntimeError(
            "缺少 DEEPSEEK_API_KEY。请在项目根目录建 .env，或设置环境变量。"
        )

    return ChatOpenAI(
        model=settings.ops_model,
        base_url=settings.ops_base_url,
        api_key=settings.deepseek_api_key,
        temperature=0,  # 工具调用场景用 0，减少随机选错工具
    )
