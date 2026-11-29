"""RAG 检索日志。

每次检索写一条多行 JSON 到 data/rag_logs.log，条与条之间空一行：

    {
      "ts": "...",
      "query": "...",
      "hits": [...]
    }

用多行 JSON 而不是 JSONL：直接打开就能读，程序用
json.JSONDecoder().raw_decode 也能逐条解析。

查看最近几条：
    python -m ops_agent.rag.trace -n 3
"""

import json
from datetime import datetime
from pathlib import Path

from ..config import settings


def log_retrieval(query: str, hits) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    path = settings.data_dir / "rag_logs.log"

    record = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "query": query,
        "hits": [
            {
                "source": h.source,
                "score": round(h.score, 4),
                "text": h.text[:200],
            }
            for h in hits
        ],
    }

    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, indent=2) + "\n\n")


def iter_logs(path: Path | None = None):
    """逐条读取多行 JSON 日志。"""
    path = path or settings.data_dir / "rag_logs.log"
    if not path.exists():
        return

    text = path.read_text(encoding="utf-8")
    decoder = json.JSONDecoder()
    i = 0
    while i < len(text):
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            break
        obj, end = decoder.raw_decode(text, i)
        yield obj
        i = end


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="查看 RAG 检索日志")
    parser.add_argument("-n", type=int, default=3, help="显示最近几条")
    args = parser.parse_args()

    rows = list(iter_logs())
    for r in rows[-args.n :]:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        print("-" * 40)
