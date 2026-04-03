from __future__ import annotations

import argparse
import json

from .service import DocumentRAGService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="独立本地文档 RAG 系统")
    subparsers = parser.add_subparsers(dest="command", required=True)

    index_pdf = subparsers.add_parser("index-pdf", help="索引 PDF")
    index_pdf.add_argument("pdf_path", help="PDF 路径")
    index_pdf.add_argument("--title", default="", help="文档标题")

    index_text = subparsers.add_parser("index-text", help="索引纯文本")
    index_text.add_argument("title", help="文档标题")
    index_text.add_argument("text", help="文档文本")

    ask = subparsers.add_parser("ask", help="执行问答检索")
    ask.add_argument("query", help="问题")
    ask.add_argument("--top-k", type=int, default=5, help="返回条数")

    read_section = subparsers.add_parser("read-section", help="读取 PDF 指定章节")
    read_section.add_argument("pdf_path", help="PDF 路径")
    read_section.add_argument("section_name", help="章节名")

    visuals = subparsers.add_parser("extract-visuals", help="提取图表和公式")
    visuals.add_argument("pdf_path", help="PDF 路径")
    visuals.add_argument("--output-dir", default="", help="图片输出目录")

    subparsers.add_parser("status", help="查看系统状态")
    subparsers.add_parser("clear", help="清空本地索引")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    service = DocumentRAGService()

    if args.command == "index-pdf":
        document_id = service.index_pdf(args.pdf_path, title=args.title or None)
        print(json.dumps({"document_id": document_id}, ensure_ascii=False, indent=2))
        return
    if args.command == "index-text":
        document_id = service.index_text(args.title, args.text)
        print(json.dumps({"document_id": document_id}, ensure_ascii=False, indent=2))
        return
    if args.command == "ask":
        print(json.dumps(service.query(args.query, top_k=args.top_k), ensure_ascii=False, indent=2))
        return
    if args.command == "read-section":
        print(json.dumps(service.read_section(args.pdf_path, args.section_name), ensure_ascii=False, indent=2))
        return
    if args.command == "extract-visuals":
        print(
            json.dumps(
                service.extract_visuals(args.pdf_path, output_dir=args.output_dir),
                ensure_ascii=False,
                indent=2,
            )
        )
        return
    if args.command == "status":
        print(json.dumps(service.status(), ensure_ascii=False, indent=2))
        return
    if args.command == "clear":
        service.clear()
        print(json.dumps({"status": "cleared"}, ensure_ascii=False, indent=2))
        return
