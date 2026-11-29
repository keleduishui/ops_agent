"""向量库工厂。

业务层只调 get_store()，不关心背后是 Chroma 还是 Milvus。

切换方式：
    # .env 或环境变量
    VECTOR_STORE=milvus

这是策略模式：同一接口，多种实现，运行时选一个。
"""

from __future__ import annotations

from ..config import settings
from .base import VectorStore


def get_store() -> VectorStore:
    """按配置返回向量库实例。"""
    name = settings.vector_store.lower()

    if name == "chroma":
        from .store_chroma import ChromaStore

        return ChromaStore()

    if name == "milvus":
        from .store_milvus import MilvusStore

        return MilvusStore()

    raise ValueError(f"未知的向量库：{name}，可选 chroma / milvus")
