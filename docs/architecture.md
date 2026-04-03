# 架构说明

## 1. 设计目标

这个子项目只做一件事：把本地文档 RAG 做成可独立运行、可独立展示、可单独开源维护的一套工程。

核心目标有三点：

- 支持 PDF 文档从解析到建库再到问答的完整链路
- 用尽量少的模块保留当前项目里最关键的检索增强能力
- 保持边界清晰，不把多 Agent、规划、研究记忆等非 RAG 能力继续耦合进来

## 2. 分层结构

```text
CLI / Console Script
  -> DocumentRAGService
    -> HybridRetriever
      -> QueryRewriter
      -> SQLite chunks index
      -> Chroma vector store
      -> BGE-M3 embedder
      -> BGE reranker
      -> Web supplement

PDFReadingService
  -> PyMuPDF
  -> pdfplumber
  -> pytesseract
```

## 3. 核心模块

### 3.1 `document_parser.py`

负责 PDF 解析与视觉提取，包括：

- 正文抽取
- 标题层级识别
- 双栏版面感知
- 表格抽取
- 公式候选行提取
- OCR 图片文本抽取

输出统一为 `ParsedDocument`。

### 3.2 `retriever.py`

负责索引与检索主链路：

- `index_pdf()`：解析 PDF 并写入 `SQLite + Chroma`
- `index_text()`：直接索引纯文本
- `retrieve()`：执行查询改写、路由、混合召回、融合、重排和校验

### 3.3 `query_rewriter.py`

负责启发式查询改写：

- 中文主题提炼
- 常见学术术语中英映射
- `survey / comparison` 扩展
- 本地检索式与外部检索式分流

### 3.4 `vector_store.py`

负责本地 Chroma 向量索引：

- 文本转向量
- 持久化 collection
- 按 source type 检索

### 3.5 `service.py`

提供对外统一接口，供 CLI 或后续 Web/API 层复用。

## 4. 检索链路

当前本地 RAG 的检索流程如下：

1. 对话增强
2. 查询改写
3. 路由到 `text_chunk / table_chunk / qa_chunk / kg_chunk`
4. 词法召回：`TF-IDF + BM25`
5. 稠密召回：`BGE-M3 + Chroma`
6. 融合：`RRF`
7. 重排：`bge-reranker-v2-m3`
8. 相关性校验
9. 低命中时补充 Web 检索结果

## 5. 当前边界

当前版本有意保留为“独立 RAG 子项目”，因此不包含：

- 多 Agent 编排
- RuntimeGraph
- 远程 LLM 路由与 provider 健康检查
- 学术搜索聚合
- 研究规划、研究记忆、综述写作

这让它更适合作为独立仓库展示本地文档 RAG 能力，而不是继续背负主工程全部复杂度。
