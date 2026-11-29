"""Milvus 实现。

和 Chroma 的差别：
1. 需要先连服务（Docker 起的 milvus-standalone），不是本地文件
2. collection 要显式定义 schema（字段类型、向量维度）
3. 距离度量用 COSINE，相似度 = 1 - distance，和 Chroma 一致
4. 写入有 flush 概念，异步落盘；查询前要 load 到内存

这些都是 Milvus 特有的，业务层不用知道。
"""

from __future__ import annotations

from typing import Sequence

from pymilvus import (
    Collection,
    CollectionSchema,
    DataType,
    FieldSchema,
    connections,
    utility,
)

from ..config import settings
from .base import Doc, Hit


class MilvusStore:
    COLLECTION = "runbooks"

    def __init__(self) -> None:
        connections.connect(
            alias="default",
            host=settings.milvus_host,
            port=str(settings.milvus_port),
            timeout=10,
        )

    def _schema(self) -> CollectionSchema:
        fields = [
            FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=64),
            FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=8192),
            FieldSchema(name="source", dtype=DataType.VARCHAR, max_length=256),
            # 维度必须和嵌入模型一致：bge-small-zh 是 512
            FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=settings.embed_dim),
        ]
        return CollectionSchema(fields=fields, description="runbooks")

    def reset(self) -> None:
        if utility.has_collection(self.COLLECTION):
            utility.drop_collection(self.COLLECTION)

    def _ensure_collection(self) -> Collection:
        if utility.has_collection(self.COLLECTION):
            return Collection(self.COLLECTION)

        col = Collection(self.COLLECTION, schema=self._schema())
        # HNSW 参数：M 控制邻居数，efConstruction 控制建索引精度
        col.create_index(
            field_name="vector",
            index_params={
                "metric_type": "COSINE",
                "index_type": "HNSW",
                "params": {"M": 16, "efConstruction": 200},
            },
        )
        return col

    def add(self, docs: Sequence[Doc]) -> None:
        if not docs:
            return
        col = self._ensure_collection()
        col.insert(
            [
                [d.id for d in docs],
                [d.text for d in docs],
                [d.source for d in docs],
                [d.vector for d in docs],
            ]
        )
        # flush 让数据落盘，否则刚写完可能查不到
        col.flush()

    def search(self, query_vector: list[float], k: int = 4) -> list[Hit]:
        col = self._ensure_collection()
        # 查询前必须 load 到内存
        col.load()

        res = col.search(
            data=[query_vector],
            anns_field="vector",
            param={"metric_type": "COSINE", "params": {"ef": 64}},
            limit=k,
            output_fields=["text", "source"],
        )

        hits: list[Hit] = []
        for hits_i in res:
            for h in hits_i:
                # Milvus 的 COSINE 返回的是相似度（越大越相似），不是距离，
                # 所以直接使用，不要再做 1 - x 的转换。
                hits.append(
                    Hit(
                        text=h.entity.get("text"),
                        source=h.entity.get("source"),
                        score=float(h.distance),
                    )
                )
        return hits

    def count(self) -> int:
        col = self._ensure_collection()
        return col.num_entities
