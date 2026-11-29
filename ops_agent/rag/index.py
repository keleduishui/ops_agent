"""建 RAG 索引：读文档 -> 切分 -> 嵌入 -> 写向量库。

写入目标由 settings.vector_store 决定（chroma / milvus）。

用法：
    python -m ops_agent.rag.index
    python -m ops_agent.rag.index --rebuild
    VECTOR_STORE=milvus python -m ops_agent.rag.index

每次运行都全量重建：先清空，再写入。
"""

import argparse
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

from ..config import settings
from .base import Doc
from .factory import get_store


def load_docs(root: Path):
    docs = []
    for p in sorted(root.rglob("*")):
        suffix = p.suffix.lower()
        if suffix == ".pdf":
            docs.extend(PyPDFLoader(str(p)).load())
        elif suffix in {".md", ".txt"}:
            docs.extend(TextLoader(str(p), encoding="utf-8").load())
    return docs


def split_docs(docs, chunk_size: int = 500, overlap: int = 50):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        separators=["\n\n", "\n", "。", "！", "？", "；", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    for i, c in enumerate(chunks):
        c.metadata["chunk_id"] = i
        # 只保留文件名，完整路径对模型没意义，还占 token
        c.metadata["source"] = Path(c.metadata["source"]).name
    return chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="建知识库索引")
    parser.add_argument("--docs", default=str(settings.runbooks_dir))
    parser.add_argument("--rebuild", action="store_true", help="清空旧索引再建")
    parser.add_argument("--chunk-size", type=int, default=500)
    parser.add_argument("--overlap", type=int, default=50)
    args = parser.parse_args()

    docs_dir = Path(args.docs)
    if not docs_dir.exists():
        raise SystemExit(f"文档目录不存在: {docs_dir}")

    docs = load_docs(docs_dir)
    if not docs:
        raise SystemExit(f"{docs_dir} 下没有 md / txt / pdf 文件")

    chunks = split_docs(docs, args.chunk_size, args.overlap)
    print(f"文档 {len(docs)} 页 -> {len(chunks)} 个 chunk")

    print(f"加载嵌入模型: {settings.embed_model}")
    model = SentenceTransformer(settings.embed_model)
    vectors = model.encode(
        [c.page_content for c in chunks], normalize_embeddings=True, batch_size=32
    ).tolist()

    print(f"目标向量库: {settings.vector_store}")
    store = get_store()

    # 全量重建：先清空，再写入
    store.reset()

    payload = [
        Doc(
            id=f"chunk-{i}",
            text=c.page_content,
            source=c.metadata["source"],
            vector=vectors[i],
        )
        for i, c in enumerate(chunks)
    ]
    store.add(payload)

    count = getattr(store, "count", lambda: len(payload))()
    print(f"写入完成：{count} 条向量")


if __name__ == "__main__":
    main()
