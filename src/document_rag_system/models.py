from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(slots=True)
class PaperSection:
    heading: str
    level: int = 1
    text: str = ""
    page_start: Optional[int] = None
    page_end: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class VisualElement:
    element_id: str
    kind: str
    page: int
    caption: str = ""
    text: str = ""
    latex: str = ""
    markdown: str = ""
    image_path: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ParsedDocument:
    document_id: str
    source_path: str
    title: str = ""
    abstract: str = ""
    full_text: str = ""
    page_texts: List[str] = field(default_factory=list)
    sections: List[PaperSection] = field(default_factory=list)
    chunks: List[str] = field(default_factory=list)
    figures: List[VisualElement] = field(default_factory=list)
    tables: List[VisualElement] = field(default_factory=list)
    formulas: List[VisualElement] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class IndexedChunk:
    chunk_id: str
    document_id: str
    source_type: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    score: float = 0.0
