# Python 后端镜像
FROM python:3.12-slim

ENV PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Debian 源换清华镜像
RUN sed -i 's|deb.debian.org|mirrors.tuna.tsinghua.edu.cn|g' \
        /etc/apt/sources.list.d/debian.sources 2>/dev/null || true

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# torch 从本地 wheel 装：CPU 版 200MB，比默认版小，且不用每次联网下载
COPY docker/wheels/ /tmp/wheels/
RUN pip install --no-cache-dir /tmp/wheels/*.whl && rm -rf /tmp/wheels

# 其余依赖走清华源。
# 关键约束说明：
#   - langgraph 系列必须成套（1.0.5 + checkpoint 2.1.2 + sqlite saver 2.0.3 + prebuilt 1.0.5），
#     混用会出现 _DeltaSnapshot / JsonPlusSerializer.dumps 等 ImportError。
#   - langchain 系列锁主版本，避免与上面冲突。
#   - transformers / tokenizers / numpy 等交给 pip 自己解析，硬锁反而会陷入无限回溯。
RUN pip install --no-cache-dir \
        "langchain==1.2.3" \
        "langchain-core==1.2.6" \
        "langchain-openai==1.1.7" \
        "langchain-community==0.4.1" \
        "langchain-huggingface>=1.2,<1.3" \
        "langchain-text-splitters>=1.1,<1.2" \
        "langgraph==1.0.5" \
        "langgraph-checkpoint==2.1.2" \
        "langgraph-checkpoint-sqlite==2.0.3" \
        "langgraph-prebuilt==1.0.5" \
        "langgraph-sdk==0.3.1" \
        "langsmith>=0.6,<0.7" \
        "openai>=2.14,<2.15" \
        "pydantic>=2.12,<3" \
        "pydantic-settings>=2.12,<3" \
        "chromadb>=1.5,<2" \
        "pymilvus>=2.5,<3" \
        "sentence-transformers>=5.2,<6" \
        "transformers==4.57.3" \
        "tokenizers==0.22.2" \
        "huggingface-hub==0.36.0" \
        "fastapi>=0.162,<0.163" \
        "uvicorn>=0.40,<0.41" \
        "redis>=8,<9" \
        "psutil>=7.2,<8" \
        "pypdf>=6.6,<7"

COPY ops_agent ./ops_agent
COPY docs ./docs
COPY eval ./eval
COPY pyproject.toml ./

RUN mkdir -p /app/data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

CMD ["python", "-m", "uvicorn", "ops_agent.api.main:app", \
     "--host", "0.0.0.0", "--port", "8000"]
