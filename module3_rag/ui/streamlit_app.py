"""Streamlit 界面：上传 PDF → 入库 → 问答并展示引用。

在 module3_rag 目录下运行：
  streamlit run ui/streamlit_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import UPLOAD_DIR, ConfigError, Settings  # noqa: E402
from app.pipeline import PipelineError, ask, ingest_file  # noqa: E402
from app.store import collection_stats, get_or_create_collection  # noqa: E402

st.set_page_config(page_title="模块3 · PDF 知识库", page_icon="📄", layout="wide")
st.title("PDF 知识库问答")
st.caption("上传 PDF → 切分向量化 → Top-K 检索 → LLM 生成答案，并展示原文引用与页码")

with st.sidebar:
    st.header("设置")
    top_k = st.slider("Top-K", min_value=1, max_value=8, value=4)
    mock = st.checkbox("Mock 模式（不调用 LLM，只看检索）", value=False)
    reset = st.checkbox("入库前清空旧知识库", value=True)
    try:
        stats = collection_stats(get_or_create_collection())
        st.metric("库中文本块", stats["count"])
    except Exception as exc:  # noqa: BLE001
        st.warning(f"读取向量库失败: {exc}")

uploaded = st.file_uploader("上传 PDF", type=["pdf"])
col_a, col_b = st.columns([1, 1])

with col_a:
    if st.button("解析并入库", type="primary", disabled=uploaded is None):
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        save_path = UPLOAD_DIR / uploaded.name
        save_path.write_bytes(uploaded.getvalue())
        try:
            settings = Settings.from_env(require_llm=False)
            result = ingest_file(save_path, settings, reset=reset, save_upload_copy=False)
            st.success(
                f"已入库《{result['source']}》：{result['pages']} 页 → {result['chunks']} 块"
                f"（embedder: {result['embedder']}）"
            )
            with st.expander("查看前 3 个文本块"):
                st.json(result["sample_chunks"])
        except (ConfigError, PipelineError) as exc:
            st.error(str(exc))

with col_b:
    st.write("也可以先用 CLI 入库示例手册：")
    st.code("python -m app.cli ingest data/sample_handbook.pdf --reset", language="bash")

st.divider()
question = st.text_input("提出问题", placeholder="例如：年假最长可以一次请几天？")
if st.button("开始问答", disabled=not question.strip()):
    try:
        settings = Settings.from_env(require_llm=not mock)
        answer = ask(question.strip(), settings, top_k=top_k, mock=mock)
        st.subheader("答案")
        st.write(answer.answer)
        st.subheader("引用依据")
        if not answer.citations:
            st.info("没有检索到可引用的原文。")
        for i, cite in enumerate(answer.citations, start=1):
            with st.expander(f"[{i}] {cite.source} · 第 {cite.page} 页 · 相似度 {cite.score:.3f}"):
                st.write(cite.text)
    except (ConfigError, PipelineError) as exc:
        st.error(str(exc))
