# 模块 3：RAG 知识库（第 7～12 天）

独立完成一个可上传 PDF 并问答的系统：解析 → 切分 → Embedding → Chroma → Top-K 检索 → LLM 生成 → **答案附带原文与页码**。

本项目**刻意少用框架魔法**，每一步都是可读的 Python 文件，方便你讲清面试原理。

## 目录

```text
module3_rag/
  app/
    models.py       # Document / Chunk / Citation 数据结构
    load_pdf.py     # Document Loader（PDF/TXT/MD）
    chunking.py     # Chunk Size + Overlap
    embeddings.py   # 本地 / OpenAI 兼容向量化
    store.py        # Chroma 持久化与相似度检索
    retrieve.py     # Retriever
    generate.py     # Prompt 组装 + LLM + 引用
    pipeline.py     # 串起整条流水线
    cli.py          # 命令行分步练习
  ui/streamlit_app.py
  data/             # 示例 PDF
  LEARN.md          # 按天学习路线（先读这个）
```

## 快速开始

在 `module3_rag` 目录打开终端：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

编辑 `.env`，填入与模块 1/2 相同的 `LLM_*` 即可。Embedding 默认 `local`（免密钥）。

```powershell
python -m app.cli make-sample
python -m app.cli ingest data/sample_handbook.pdf --reset
python -m app.cli ask "年假最长可以一次请几天？" --mock
python -m app.cli ask "年假最长可以一次请几天？"
```

图形界面：

```powershell
streamlit run ui/streamlit_app.py
```

## 验收对照

| 要求 | 对应位置 |
| --- | --- |
| 上传 PDF | Streamlit 上传，或 `cli ingest` |
| 自动解析并切分 | `load_pdf.py` + `chunking.py` |
| Embedding | `embeddings.py` |
| Chroma 保存 | `store.py` → `chroma_db/` |
| Top-K 检索 | `retrieve.py` / `store.similarity_search` |
| LLM 生成 | `generate.py` |
| 显示原文与页码 | `Answer.citations`（CLI JSON / UI expander） |

## 加分认知

Hybrid Search、Reranker 的原理与解决的问题见 `LEARN.md` 第 12 天，本仓库不强制实现。
