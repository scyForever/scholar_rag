# 文档检索增强问答系统

面向本地 PDF 与长文档问答场景的独立 RAG 项目，支持从 PDF 解析、知识入库到混合检索与问答支撑的完整链路。

这个目录从 `ScholarAgent` 主工程中单独抽离，目标不是复刻整套多 Agent 系统，而是把“本地文档 RAG”做成一个边界清晰、可独立运行、可单独开源维护的项目。

## 1. 项目背景

很多 RAG demo 只覆盖“切块 + 向量检索 + 生成”这一条最短路径，但在真实文档问答场景里，问题通常出现在更前面的几个环节：

- PDF 结构复杂，章节、表格、公式、图片混在一起
- 只做向量检索时，关键词、指标、表格类问题容易漏召回
- 长文档连续提问时，检索路径不稳定
- 项目结构混乱时，很难单独展示 RAG 工程能力

这个项目就是为了解决“本地文档 RAG 链路不完整、效果不稳定、工程边界不清晰”的问题。

## 2. 任务定义

本项目的任务是构建一个面向本地 PDF 与长文档问答的独立 RAG 系统，打通以下流程：

1. PDF 解析
2. 文档分块与知识入库
3. 查询改写与检索路由
4. 混合召回、融合与重排
5. 问答结果支撑与最小可解释 trace

项目目标不是做大而全的 Agent 平台，而是把本地文档 RAG 的核心能力拆清楚、做完整、做成可以单独复用和展示的工程。

## 3. 核心能力

- PDF 解析：支持正文抽取、章节识别、双栏版面感知、表格抽取、公式候选行提取和基础 OCR
- 异构分块：支持 `text_chunk / table_chunk / qa_chunk / kg_chunk`
- 查询改写：支持中文主题提炼、学术术语英文化、`survey / comparison` 扩展
- 混合检索：支持 `TF-IDF + BM25 + BGE-M3 + Chroma`
- 结果融合：支持 `RRF`
- 结果重排：支持 `bge-reranker-v2-m3`
- 结果补充：低命中时可选 Web supplement
- 工程入口：提供 CLI、`python -m` 入口和最小验证脚本

## 4. 仓库结构

```text
document_rag_system/
  README.md
  LICENSE
  pyproject.toml
  requirements.txt
  run.py
  verify_rag.py
  docs/
    architecture.md
    resume_interview_guide.md
  src/document_rag_system/
    __init__.py
    __main__.py
    cli.py
    config.py
    models.py
    document_parser.py
    query_rewriter.py
    embedder.py
    reranker.py
    vector_store.py
    web_search.py
    retriever.py
    service.py
```

## 5. 安装与运行

### 5.1 安装

推荐在虚拟环境中安装：

```bash
cd projects/document_rag_system
pip install -e .
```

如果只想快速体验，也可以：

```bash
pip install -r requirements.txt
```

### 5.2 模型与 OCR 依赖

建议提前配置本地模型路径：

```bash
export BGE_M3_MODEL_PATH="/你的本地/bge-m3"
export BGE_RERANKER_MODEL_PATH="/你的本地/bge-reranker-v2-m3"
```

如果需要 OCR，还需要本机已安装 `tesseract`：

```bash
tesseract --version
```

## 6. 使用方式

### 6.1 CLI 方式

索引纯文本：

```bash
document-rag index-text "RAG介绍" "RAG 通过先检索再生成降低幻觉。"
```

索引 PDF：

```bash
document-rag index-pdf /path/to/paper.pdf --title "My Paper"
```

执行问答：

```bash
document-rag ask "RAG系统如何提升答案准确性" --top-k 5
```

读取章节：

```bash
document-rag read-section /path/to/paper.pdf method
```

提取图表：

```bash
document-rag extract-visuals /path/to/paper.pdf --output-dir cache/figures
```

查看状态：

```bash
document-rag status
```

### 6.2 Python 方式

```python
from document_rag_system import DocumentRAGService

service = DocumentRAGService()
service.index_text(
    "RAG设计说明",
    "RAG系统通过先检索再生成的方式降低幻觉。",
)
result = service.query("RAG为什么能提升答案准确性", top_k=3)
print(result["results"][0]["content"])
```

### 6.3 兼容旧入口

如果你还想保持之前的启动方式，也可以继续使用：

```bash
python run.py ask "RAG系统如何提升答案准确性"
```

## 7. 最小验证

```bash
python verify_rag.py
```

这个脚本会：

- 清空本地索引
- 写入一份演示文本
- 执行一次问答检索
- 校验是否成功返回结果

## 8. 架构概览

当前系统主链路如下：

```text
CLI / Python API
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

检索流程是：

1. 对话增强
2. 查询改写
3. 路由到 `text_chunk / table_chunk / qa_chunk / kg_chunk`
4. 词法召回：`TF-IDF + BM25`
5. 稠密召回：`BGE-M3 + Chroma`
6. `RRF` 融合
7. `bge-reranker-v2-m3` 重排
8. 相关性校验
9. 低命中时补充 Web 检索结果

## 9. 对比普通 RAG Demo 的优势

- 不是只做向量检索，而是补了 PDF 结构化解析和混合召回
- 不是只存正文块，而是支持正文、表格、QA 对、知识关系等异构索引
- 不是只靠单一路径召回，而是加了查询改写、路由、融合和重排
- 不是主工程里的一个隐含模块，而是整理成了可独立运行、可独立开源维护的仓库结构

## 10. 当前边界

这个子项目刻意不包含以下能力：

- 多 Agent 编排
- RuntimeGraph
- 学术搜索聚合
- 研究规划与研究记忆
- 远程 LLM provider 调度

这样做是为了让它保持“独立 RAG 仓库”的清晰边界。

## 11. 文档

- 架构说明：[docs/architecture.md](docs/architecture.md)
- 简历与面试项目说明：[docs/resume_interview_guide.md](docs/resume_interview_guide.md)

## 12. License

本项目当前使用 `MIT License`。如果后续你想和主仓库统一为其它许可证，可以直接替换 [LICENSE](LICENSE)。
