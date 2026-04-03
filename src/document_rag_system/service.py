from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict, List

from .document_parser import DOCUMENT_SERVICE
from .retriever import HybridRetriever


class DocumentRAGService:
    def __init__(self) -> None:
        self.retriever = HybridRetriever()

    def index_pdf(self, pdf_path: str, title: str | None = None, metadata: Dict[str, Any] | None = None) -> str:
        return self.retriever.index_pdf(pdf_path, title=title, metadata=metadata)

    def index_text(self, title: str, text: str, metadata: Dict[str, Any] | None = None) -> str:
        return self.retriever.index_text(title, text, metadata=metadata)

    def query(
        self,
        question: str,
        *,
        top_k: int | None = None,
        chat_history: List[Dict[str, str]] | None = None,
    ) -> Dict[str, Any]:
        result = self.retriever.retrieve(question, chat_history=chat_history, top_k=top_k)
        return {
            **result,
            "results": [asdict(item) for item in result["results"]],
        }

    def parse_pdf(self, pdf_path: str, *, target_section: str = "") -> Dict[str, Any]:
        return asdict(DOCUMENT_SERVICE.parse_pdf(pdf_path, target_section=target_section))

    def read_section(self, pdf_path: str, section_name: str, max_chunks: int = 5) -> Dict[str, Any]:
        payload = DOCUMENT_SERVICE.read_section(pdf_path, section_name=section_name, max_chunks=max_chunks)
        payload["matched_sections"] = [asdict(item) for item in payload["matched_sections"]]
        return payload

    def extract_visuals(
        self,
        pdf_path: str,
        *,
        page_numbers: List[int] | None = None,
        output_dir: str = "",
        enable_ocr: bool = True,
    ) -> Dict[str, Any]:
        payload = DOCUMENT_SERVICE.extract_visuals(
            pdf_path,
            page_numbers=page_numbers,
            output_dir=output_dir,
            enable_ocr=enable_ocr,
        )
        payload["figures"] = [asdict(item) for item in payload["figures"]]
        payload["tables"] = [asdict(item) for item in payload["tables"]]
        payload["formulas"] = [asdict(item) for item in payload["formulas"]]
        return payload

    def clear(self) -> None:
        self.retriever.clear()

    def status(self) -> Dict[str, Any]:
        return self.retriever.status()
