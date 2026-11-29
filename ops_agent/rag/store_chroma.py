"""Chroma 实现。"""

from __future__ import annotations

from typing import Sequence

import chromadb

from ..config import settings
from .base import Doc, Hit


class ChromaStore:
    """Chroma 实现。

    collection 可自定义：测试时用独立集合，避免误删正式索引。
    """

    def __init__(self, collection: str = "runbooks") -> None:
        self.collection_name = collection
        settings.chroma_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(settings.chroma_dir))

    def reset(self) -> None:
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:
            # 集合不存在时 delete 会抛异常，忽略即可
            pass

    def _collection(self, create: bool = True):
        if create:
            return self.client.get_or_create_collection(
                self.collection_name, metadata={"hnsw:space": "cosine"}
            )
        return self.client.get_collection(self.collection_name)

    def add(self, docs: Sequence[Doc]) -> None:
        if not docs:
            return
        col = self._collection(create=True)
        col.add(
            ids=[d.id for d in docs],
            documents=[d.text for d in docs],
            embeddings=[d.vector for d in docs],
            metadatas=[{"source": d.source} for d in docs],
        )

    def search(self, query_vector: list[float], k: int = 4) -> list[Hit]:
        col = self._collection(create=False)
        res = col.query(
            query_embeddings=[query_vector],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )

        hits: list[Hit] = []
        for text, meta, dist in zip(
            res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            # cosine 距离 0 最相似，转成相似度
            hits.append(
                Hit(text=text, source=meta.get("source", "?"), score=1 - float(dist))
            )
        return hits

    def count(self) -> int:
        return self._collection(create=False).count()
