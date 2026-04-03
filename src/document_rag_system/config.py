from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]


@dataclass(slots=True)
class AppSettings:
    project_name: str = "DocumentRAGSystem"
    base_dir: Path = BASE_DIR
    data_dir: Path = BASE_DIR / "data"
    cache_dir: Path = BASE_DIR / "cache"
    memory_dir: Path = BASE_DIR / "data" / "memory"
    vector_db_dir: Path = BASE_DIR / "data" / "vector_db"
    rag_db_path: Path = BASE_DIR / "data" / "memory" / "rag_index.db"
    rag_chunk_size: int = int(os.getenv("RAG_CHUNK_SIZE", "500"))
    rag_chunk_overlap: int = int(os.getenv("RAG_CHUNK_OVERLAP", "50"))
    rag_rrf_k: int = int(os.getenv("RAG_RRF_K", "60"))
    rag_cc_alpha: float = float(os.getenv("RAG_CC_ALPHA", "0.6"))
    rag_top_k: int = int(os.getenv("RAG_TOP_K", "8"))
    rag_parallel_workers: int = int(os.getenv("RAG_PARALLEL_WORKERS", "8"))
    vector_collection_name: str = os.getenv("RAG_VECTOR_COLLECTION", "rag_chunks")
    enable_web_supplement: bool = os.getenv("RAG_ENABLE_WEB_SUPPLEMENT", "true").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    bge_m3_model_path: str = os.getenv("BGE_M3_MODEL_PATH", "/media/a1/16T/lcy/models/bge-m3")
    bge_m3_batch_size: int = int(os.getenv("BGE_M3_BATCH_SIZE", "8"))
    bge_m3_max_length: int = int(os.getenv("BGE_M3_MAX_LENGTH", "1024"))
    bge_m3_use_fp16: bool = os.getenv("BGE_M3_USE_FP16", "false").lower() in {"1", "true", "yes", "on"}
    bge_reranker_model_path: str = os.getenv(
        "BGE_RERANKER_MODEL_PATH",
        "/media/a1/16T/lcy/models/bge-reranker-v2-m3",
    )
    bge_reranker_batch_size: int = int(os.getenv("BGE_RERANKER_BATCH_SIZE", "16"))
    bge_reranker_use_fp16: bool = os.getenv("BGE_RERANKER_USE_FP16", "false").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

    def ensure_runtime_dirs(self) -> None:
        for path in (self.data_dir, self.cache_dir, self.memory_dir, self.vector_db_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = AppSettings()
settings.ensure_runtime_dirs()
