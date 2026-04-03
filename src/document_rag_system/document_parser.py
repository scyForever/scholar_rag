from __future__ import annotations

from hashlib import md5
from pathlib import Path
import re
from typing import Any, Dict, Iterable, List
from uuid import uuid4

from .models import PaperSection, ParsedDocument, VisualElement

try:
    import fitz
except ImportError:  # pragma: no cover
    fitz = None

try:
    import pdfplumber
except ImportError:  # pragma: no cover
    pdfplumber = None

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None


SECTION_HEADING_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*)?\.?\s*(abstract|introduction|background|related work|method|methods|methodology|approach|experiment|experiments|results|discussion|conclusion|limitations|appendix)\b",
    flags=re.IGNORECASE,
)
FORMULA_LINE_RE = re.compile(r"[=+\-*/^_\\]|(?:\([0-9]{1,3}\)\s*$)")
FIGURE_CAPTION_RE = re.compile(r"^(figure|fig\.)\s*\d+", flags=re.IGNORECASE)


def _clean_text(text: str) -> str:
    return "\n".join(line.rstrip() for line in str(text or "").replace("\r", "\n").splitlines()).strip()


def _normalize_inline_whitespace(text: str) -> str:
    return re.sub(r"[ \t]+", " ", str(text or "")).strip()


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip().lower())
    return cleaned.strip("-") or "document"


def _chunk_text(text: str, chunk_size: int = 1200, overlap: int = 200) -> List[str]:
    normalized = " ".join(str(text or "").split())
    if not normalized:
        return []
    chunks: List[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + chunk_size, len(normalized))
        chunks.append(normalized[start:end])
        if end >= len(normalized):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _normalize_heading(text: str) -> str:
    return re.sub(r"^\d+(?:\.\d+)*\.?\s*", "", str(text or "").strip()).strip().lower()


def _looks_like_heading(text: str, font_size: float, median_font_size: float) -> bool:
    cleaned = _normalize_inline_whitespace(text)
    if len(cleaned) > 140 or not cleaned:
        return False
    if SECTION_HEADING_RE.match(cleaned):
        return True
    if font_size >= median_font_size + 1.2 and len(cleaned.split()) <= 12:
        return True
    if cleaned.isupper() and len(cleaned.split()) <= 10:
        return True
    if re.match(r"^\d+(?:\.\d+)*\s+[A-Z][\w-]+", cleaned):
        return True
    return False


class PDFReadingService:
    def parse_pdf(
        self,
        pdf_path: str,
        *,
        target_section: str = "",
        chunk_size: int = 1200,
        overlap: int = 200,
    ) -> ParsedDocument:
        path = Path(pdf_path).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"PDF 不存在: {pdf_path}")

        if fitz is None:
            return ParsedDocument(
                document_id=self._document_id(path),
                source_path=str(path),
                metadata={"parser_backend": "unavailable", "warnings": ["PyMuPDF 未安装。"]},
            )

        with fitz.open(path) as doc:
            page_texts: List[str] = []
            section_candidates: List[Dict[str, Any]] = []
            full_lines: List[str] = []
            for page_index, page in enumerate(doc):
                page_payload = page.get_text("dict")
                page_lines, page_candidates = self._extract_page_lines(page_payload, page_index + 1)
                page_text = "\n".join(line["text"] for line in page_lines if line["text"])
                page_texts.append(_clean_text(page_text))
                full_lines.extend(item["text"] for item in page_lines if item["text"])
                section_candidates.extend(page_candidates)

        full_text = _clean_text("\n\n".join(page_texts))
        sections = self._build_sections(section_candidates, full_lines)
        if target_section:
            sections = self._filter_sections(sections, target_section)
        figures, formulas = self._extract_visual_placeholders(path)
        tables = self._extract_tables(path)
        chunks = self._build_chunks_from_sections(sections, chunk_size=chunk_size, overlap=overlap)
        return ParsedDocument(
            document_id=self._document_id(path),
            source_path=str(path),
            title=self._infer_title(page_texts),
            abstract=self._infer_abstract(full_text, sections),
            full_text=full_text,
            page_texts=page_texts,
            sections=sections,
            chunks=chunks,
            figures=figures,
            tables=tables,
            formulas=formulas,
            metadata={
                "parser_backend": "pymupdf",
                "page_count": len(page_texts),
                "double_column_detected": any(item.metadata.get("layout") == "double_column" for item in sections),
                "target_section": target_section,
            },
        )

    def extract_visuals(
        self,
        pdf_path: str,
        *,
        page_numbers: List[int] | None = None,
        output_dir: str = "",
        enable_ocr: bool = True,
    ) -> Dict[str, Any]:
        path = Path(pdf_path).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"PDF 不存在: {pdf_path}")
        if fitz is None:
            return {
                "pdf_path": str(path),
                "figures": [],
                "tables": [],
                "formulas": [],
                "metadata": {"ocr_enabled": False, "warnings": ["PyMuPDF 未安装。"]},
            }
        target_pages = set(page_numbers or [])
        image_dir = Path(output_dir).expanduser() if output_dir else Path("cache/figures") / _slug(path.stem)
        image_dir.mkdir(parents=True, exist_ok=True)

        figures: List[VisualElement] = []
        formulas: List[VisualElement] = []
        with fitz.open(path) as doc:
            for page_index, page in enumerate(doc):
                page_no = page_index + 1
                if target_pages and page_no not in target_pages:
                    continue
                page_text = _clean_text(page.get_text("text"))
                figure_captions = self._find_caption_lines(page_text, FIGURE_CAPTION_RE)
                for image_index, image_info in enumerate(page.get_images(full=True)):
                    xref = image_info[0]
                    image_path = ""
                    try:
                        pixmap = fitz.Pixmap(doc, xref)
                        if pixmap.alpha:
                            pixmap = fitz.Pixmap(fitz.csRGB, pixmap)
                        image_path = str(image_dir / f"page-{page_no:03d}-img-{image_index:02d}.png")
                        pixmap.save(image_path)
                    except Exception:
                        image_path = ""
                    ocr_text = self._ocr_image(image_path) if enable_ocr else ""
                    figures.append(
                        VisualElement(
                            element_id=str(uuid4()),
                            kind="figure",
                            page=page_no,
                            caption=figure_captions[image_index] if image_index < len(figure_captions) else "",
                            text=ocr_text,
                            latex=self._formula_to_latex(ocr_text) if ocr_text else "",
                            markdown=self._table_like_markdown(ocr_text),
                            image_path=image_path,
                            metadata={"ocr_used": bool(ocr_text)},
                        )
                    )
                formulas.extend(self._extract_formula_lines(page_text, page_no))
        tables = self._extract_tables(path, page_numbers=page_numbers)
        return {
            "pdf_path": str(path),
            "figures": figures,
            "tables": tables,
            "formulas": formulas,
            "metadata": {
                "ocr_enabled": enable_ocr and pytesseract is not None and Image is not None,
                "image_dir": str(image_dir),
            },
        }

    def read_section(self, pdf_path: str, *, section_name: str, max_chunks: int = 5) -> Dict[str, Any]:
        document = self.parse_pdf(pdf_path, target_section=section_name)
        return {
            "pdf_path": pdf_path,
            "title": document.title,
            "matched_sections": document.sections[:max_chunks],
            "chunks": document.chunks[:max_chunks],
            "abstract": document.abstract,
            "metadata": document.metadata,
        }

    def _document_id(self, path: Path) -> str:
        digest = md5(str(path).encode("utf-8"), usedforsecurity=False).hexdigest()
        return f"{_slug(path.stem)}-{digest[:12]}"

    def _extract_page_lines(self, page_payload: Dict[str, Any], page_no: int) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        lines: List[Dict[str, Any]] = []
        font_sizes: List[float] = []
        blocks = [block for block in page_payload.get("blocks", []) if block.get("type") == 0]
        if not blocks:
            return [], []
        page_width = max(float(block.get("bbox", [0, 0, 0, 0])[2]) for block in blocks)
        left_count = sum(1 for block in blocks if float(block.get("bbox", [0, 0, 0, 0])[0]) < page_width * 0.45)
        right_count = sum(1 for block in blocks if float(block.get("bbox", [0, 0, 0, 0])[0]) > page_width * 0.55)
        layout = "double_column" if left_count >= 2 and right_count >= 2 else "single_column"

        for block in blocks:
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                text = "".join(span.get("text", "") for span in spans).strip()
                if not text:
                    continue
                size = max(float(span.get("size") or 0.0) for span in spans) if spans else 0.0
                bbox = line.get("bbox", block.get("bbox", [0, 0, 0, 0]))
                font_sizes.append(size)
                lines.append(
                    {
                        "text": _normalize_inline_whitespace(text),
                        "font_size": size,
                        "bbox": bbox,
                        "page": page_no,
                        "layout": layout,
                    }
                )

        median_font = sorted(font_sizes)[len(font_sizes) // 2] if font_sizes else 10.0
        if layout == "double_column":
            lines.sort(key=lambda item: (item["page"], 0 if item["bbox"][0] < page_width / 2 else 1, item["bbox"][1], item["bbox"][0]))
        else:
            lines.sort(key=lambda item: (item["page"], item["bbox"][1], item["bbox"][0]))
        section_candidates = [
            item
            for item in lines
            if _looks_like_heading(item["text"], item["font_size"], median_font)
        ]
        return lines, section_candidates

    def _build_sections(self, candidates: List[Dict[str, Any]], full_lines: List[str]) -> List[PaperSection]:
        normalized_lines = [_normalize_inline_whitespace(line) for line in full_lines if _normalize_inline_whitespace(line)]
        if not normalized_lines:
            return []
        headings = {_normalize_inline_whitespace(item["text"]): item for item in candidates}
        sections: List[PaperSection] = []
        current_heading = "全文"
        current_page = 1
        buffer: List[str] = []
        for line in normalized_lines:
            heading_meta = headings.get(line)
            if heading_meta is not None and buffer:
                sections.append(
                    PaperSection(
                        heading=current_heading,
                        level=1,
                        text=_clean_text("\n".join(buffer)),
                        page_start=current_page,
                        page_end=heading_meta["page"],
                        metadata={"layout": heading_meta.get("layout", "single_column")},
                    )
                )
                current_heading = line
                current_page = heading_meta["page"]
                buffer = []
                continue
            if heading_meta is not None and not buffer:
                current_heading = line
                current_page = heading_meta["page"]
                continue
            buffer.append(line)
        if buffer:
            sections.append(
                PaperSection(
                    heading=current_heading,
                    level=1,
                    text=_clean_text("\n".join(buffer)),
                    page_start=current_page,
                    page_end=current_page,
                    metadata={"layout": "single_column"},
                )
            )
        if not sections:
            sections.append(PaperSection(heading="全文", level=1, text=_clean_text("\n".join(normalized_lines))))
        return [section for section in sections if section.text.strip()]

    def _filter_sections(self, sections: List[PaperSection], target_section: str) -> List[PaperSection]:
        target = _normalize_heading(target_section)
        matched = [section for section in sections if target in _normalize_heading(section.heading)]
        if matched:
            return matched
        keyword_map = {
            "methodology": ["method", "methods", "methodology", "approach"],
            "method": ["method", "methods", "methodology", "approach"],
            "conclusion": ["conclusion", "discussion", "limitations"],
            "result": ["result", "results", "experiment", "experiments"],
        }
        aliases = keyword_map.get(target, [target])
        return [section for section in sections if any(alias in _normalize_heading(section.heading) for alias in aliases)]

    def _build_chunks_from_sections(self, sections: List[PaperSection], *, chunk_size: int, overlap: int) -> List[str]:
        chunks: List[str] = []
        for section in sections:
            section_chunks = _chunk_text(section.text, chunk_size=chunk_size, overlap=overlap)
            chunks.extend([f"[{section.heading}] {chunk}" for chunk in section_chunks if chunk])
        return chunks

    def _infer_title(self, page_texts: List[str]) -> str:
        first_page = page_texts[0] if page_texts else ""
        for line in first_page.splitlines():
            cleaned = _normalize_inline_whitespace(line)
            if 6 <= len(cleaned) <= 220 and not SECTION_HEADING_RE.match(cleaned):
                return cleaned
        return ""

    def _infer_abstract(self, full_text: str, sections: List[PaperSection]) -> str:
        for section in sections:
            if _normalize_heading(section.heading).startswith("abstract"):
                return section.text[:2000]
        lowered = full_text.lower()
        marker = lowered.find("abstract")
        if marker >= 0:
            return full_text[marker : marker + 2000]
        return full_text[:1200]

    def _extract_visual_placeholders(self, path: Path) -> tuple[List[VisualElement], List[VisualElement]]:
        figures: List[VisualElement] = []
        formulas: List[VisualElement] = []
        if fitz is None:
            return figures, formulas
        with fitz.open(path) as doc:
            for page_index, page in enumerate(doc):
                page_no = page_index + 1
                page_text = _clean_text(page.get_text("text"))
                for line in self._find_caption_lines(page_text, FIGURE_CAPTION_RE):
                    figures.append(
                        VisualElement(
                            element_id=str(uuid4()),
                            kind="figure",
                            page=page_no,
                            caption=line,
                            metadata={"source": "caption"},
                        )
                    )
                formulas.extend(self._extract_formula_lines(page_text, page_no))
        return figures, formulas

    def _extract_tables(self, path: Path, *, page_numbers: List[int] | None = None) -> List[VisualElement]:
        tables: List[VisualElement] = []
        selected_pages = set(page_numbers or [])
        if pdfplumber is None:
            return tables
        with pdfplumber.open(path) as pdf:
            for page_index, page in enumerate(pdf.pages):
                page_no = page_index + 1
                if selected_pages and page_no not in selected_pages:
                    continue
                for table in page.extract_tables() or []:
                    markdown = self._rows_to_markdown(table)
                    if not markdown:
                        continue
                    tables.append(
                        VisualElement(
                            element_id=str(uuid4()),
                            kind="table",
                            page=page_no,
                            markdown=markdown,
                            text=markdown,
                            metadata={"source": "pdfplumber"},
                        )
                    )
        return tables

    def _rows_to_markdown(self, rows: Iterable[Iterable[Any]]) -> str:
        cleaned_rows = [[_normalize_inline_whitespace(str(cell or "")) for cell in row] for row in rows]
        cleaned_rows = [row for row in cleaned_rows if any(cell for cell in row)]
        if not cleaned_rows:
            return ""
        header = cleaned_rows[0]
        divider = ["---" for _ in header]
        markdown_lines = [
            "| " + " | ".join(header) + " |",
            "| " + " | ".join(divider) + " |",
        ]
        markdown_lines.extend("| " + " | ".join(row) + " |" for row in cleaned_rows[1:] if row)
        return "\n".join(markdown_lines)

    def _find_caption_lines(self, page_text: str, pattern: re.Pattern[str]) -> List[str]:
        return [_normalize_inline_whitespace(line) for line in page_text.splitlines() if pattern.match(_normalize_inline_whitespace(line))]

    def _extract_formula_lines(self, page_text: str, page_no: int) -> List[VisualElement]:
        formulas: List[VisualElement] = []
        for line in page_text.splitlines():
            cleaned = _normalize_inline_whitespace(line)
            if len(cleaned) < 6:
                continue
            if FORMULA_LINE_RE.search(cleaned) and any(char.isalpha() for char in cleaned):
                formulas.append(
                    VisualElement(
                        element_id=str(uuid4()),
                        kind="formula",
                        page=page_no,
                        text=cleaned,
                        latex=self._formula_to_latex(cleaned),
                        metadata={"source": "text_line"},
                    )
                )
        return formulas

    def _formula_to_latex(self, text: str) -> str:
        normalized = str(text or "")
        replacements = {
            "≤": r"\leq ",
            "≥": r"\geq ",
            "×": r"\times ",
            "∑": r"\sum ",
            "∏": r"\prod ",
            "α": r"\alpha ",
            "β": r"\beta ",
            "γ": r"\gamma ",
            "λ": r"\lambda ",
            "μ": r"\mu ",
            "σ": r"\sigma ",
        }
        for source, target in replacements.items():
            normalized = normalized.replace(source, target)
        normalized = normalized.replace("^", "^{").replace("_", "_{")
        normalized = re.sub(r"([A-Za-z0-9}])\{(?=[^\s])", r"\1", normalized)
        return normalized

    def _ocr_image(self, image_path: str) -> str:
        if not image_path or pytesseract is None or Image is None:
            return ""
        try:
            with Image.open(image_path) as image:
                return _clean_text(pytesseract.image_to_string(image))
        except Exception:
            return ""

    def _table_like_markdown(self, text: str) -> str:
        lines = [_normalize_inline_whitespace(line) for line in text.splitlines() if _normalize_inline_whitespace(line)]
        if len(lines) < 2:
            return ""
        rows = [re.split(r"\s{2,}", line) for line in lines]
        max_columns = max(len(row) for row in rows)
        if max_columns < 2:
            return ""
        normalized_rows = [row + [""] * (max_columns - len(row)) for row in rows[:8]]
        return self._rows_to_markdown(normalized_rows)


DOCUMENT_SERVICE = PDFReadingService()
