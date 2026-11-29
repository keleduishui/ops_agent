"""向量库抽象。

Chroma 和 Milvus 各有一个实现，上层只依赖这里定义的协议：

    reset()  清空索引
    add()    批量写入
    search() 按向量查询 top-k

embedding 由调用方负责，向量库只存向量和原文。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, Sequence


@dataclass
class Hit:
    """检索结果。"""

    text: str
    source: str
    score: float


@dataclass
class Doc:
    """待写入的文档块。"""

    id: str
    text: str
    source: str
    vector: list[float]


class VectorStore(Protocol):
    """向量库协议。

    不要求继承，任何实现了这三个方法的类都可以替换进来。
    """

    def reset(self) -> None:
        """清空索引，用于重建。"""
        ...

    def add(self, docs: Sequence[Doc]) -> None:
        """批量写入。"""
        ...

    def search(self, query_vector: list[float], k: int = 4) -> list[Hit]:
        """按向量查询最相似的 k 条。"""
        ...
