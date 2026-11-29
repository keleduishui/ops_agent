"""检索层：查向量库，返回带来源的片段。

写入在 index.py（离线跑），查询在本文件（每次提问都跑）。
底层用哪个向量库由 rag.factory 决定。
"""

from __future__ import annotations

from sentence_transformers import SentenceTransformer

from ..config import settings
from .base import Hit
from .factory import get_store as get_backend
from .trace import log_retrieval

__all__ = ["Hit", "RunbookStore", "get_store"]


class RunbookStore:
    """对外只暴露 search，屏蔽底层向量库差异。"""

    def __init__(self) -> None:
        self.model = SentenceTransformer(settings.embed_model)
        self.backend = get_backend()

    def search(self, query: str, k: int = 4, log: bool = True) -> list[Hit]:
        vec = self.model.encode([query], normalize_embeddings=True).tolist()[0]
        hits = self.backend.search(vec, k=k)

        if log:
            log_retrieval(query, hits)

        return hits


_store: RunbookStore | None = None


def get_store() -> RunbookStore:
    """延迟初始化：第一次查询时才加载模型。"""
    global _store
    if _store is None:
        _store = RunbookStore()
    return _store
