from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from document_rag_system import DocumentRAGService


def main() -> None:
    service = DocumentRAGService()
    service.clear()
    document_id = service.index_text(
        "RAG系统设计说明",
        (
            "RAG系统通过先检索再生成的方式降低幻觉。"
            "系统使用SQLite保存元数据，使用Chroma保存向量索引。"
            "检索阶段结合TF-IDF、BM25和稠密向量召回，再通过RRF融合和BGE重排序提升效果。"
        ),
        metadata={"source": "verify"},
    )
    result = service.query("RAG系统如何提升答案准确性", top_k=3)
    assert document_id
    assert result["results"], "验证失败：未返回检索结果。"
    assert result["trace"]["indexed_chunk_count"] >= 1
    summary = {
        "document_id": document_id,
        "top_result_preview": result["results"][0]["content"][:120],
        "indexed_chunk_count": result["trace"]["indexed_chunk_count"],
        "validated_count": result["trace"]["validated_count"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
