"""验证向量库抽象层：用隔离的临时集合测试接口契约。

重要：测试不能用生产集合！
第一版直接 store.reset() 把真实索引删了，导致评测全部失败。
现在给 ChromaStore 支持自定义 collection 名，测试用 tc-test 集合。

这个测试证明：
1. VectorStore 协议能被任何实现满足
2. factory 按配置返回正确类型
3. 写入后能检索，分数合理
4. Milvus 实现能导入（不连服务）
"""

import os
import shutil
import tempfile
from pathlib import Path

import pytest

from ops_agent.config import settings
from ops_agent.rag.base import Doc
from ops_agent.rag.factory import get_store
from ops_agent.rag.store_chroma import ChromaStore


@pytest.fixture
def isolated_chroma(tmp_path, monkeypatch):
    """独立的临时目录 + 临时集合名，绝不碰生产索引。"""
    monkeypatch.setattr(settings, "chroma_dir", tmp_path / "chroma")
    store = ChromaStore(collection="test-collection")
    yield store
    store.reset()


def test_factory_returns_chroma():
    """默认配置应返回 ChromaStore。"""
    assert settings.vector_store == "chroma"
    assert type(get_store()).__name__ == "ChromaStore"


def test_protocol_shape():
    """任何实现都必须有 reset / add / search。"""
    store = get_store()
    for method in ("reset", "add", "search"):
        assert hasattr(store, method), f"缺少方法 {method}"


def test_chroma_roundtrip(isolated_chroma):
    """写入后能检索到，且分数合理。"""
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(settings.embed_model)

    texts = ["磁盘使用率超过 90% 触发严重告警", "CPU 使用率超过 85% 持续 5 分钟"]
    vecs = model.encode(texts, normalize_embeddings=True).tolist()

    isolated_chroma.add(
        [
            Doc(id="t-0", text=texts[0], source="磁盘.md", vector=vecs[0]),
            Doc(id="t-1", text=texts[1], source="CPU.md", vector=vecs[1]),
        ]
    )

    q = model.encode(["磁盘满了怎么办"], normalize_embeddings=True).tolist()[0]
    hits = isolated_chroma.search(q, k=2)

    assert len(hits) == 2
    assert hits[0].source == "磁盘.md", f"应命中文档，实际 {hits[0].source}"
    assert 0 < hits[0].score <= 1


def test_milvus_store_importable():
    """Milvus 实现能被导入，说明依赖和语法没问题。"""
    from ops_agent.rag.store_milvus import MilvusStore

    assert hasattr(MilvusStore, "add")
    assert hasattr(MilvusStore, "search")


def test_invalid_store_name(monkeypatch):
    """配置错误时要报清晰的错，而不是静默失败。"""
    monkeypatch.setattr(settings, "vector_store", "redis")

    with pytest.raises(ValueError, match="redis"):
        get_store()
