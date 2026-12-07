# 模块 3 学习路线（边跑边学）

先把示例跑通，再按天读对应源码。每读完一天，合上电脑问自己文末那两个问题。

---

## 第 0 步：跑通验收闭环（30 分钟）

```powershell
cd D:\works_finding\module3_rag
.\.venv\Scripts\Activate.ps1
python -m app.cli make-sample
python -m app.cli inspect-chunks data/sample_handbook.pdf
python -m app.cli ingest data/sample_handbook.pdf --reset
python -m app.cli ask "年假最长可以一次请几天？" --mock
python -m app.cli ask "年假最长可以一次请几天？"
```

观察：

1. `inspect-chunks` 里每块有没有 **页码**？
2. `--mock` 时有没有 **citations**？
3. 真实 `ask` 的答案是否和手册一致？

---

## 第 7 天：Document Loader

读：`app/models.py`、`app/load_pdf.py`

要理解：

- `Document = page_content + source + page`
- PDF 必须**按页**抽文本，页码才能一路传到引用
- 扫描件 PDF 没有文字层，普通 Loader 会失败（需要 OCR）

自测：

- 为什么验收强调「显示页码」？页码最初是在哪一步产生的？

---

## 第 8 天：Chunking

读：`app/chunking.py`

要理解：

- `chunk_size`：单块多长
- `chunk_overlap`：相邻块重复多少，防止句子被切断
- 为什么整篇向量化不好：局部语义被平均掉

实验：

```powershell
python -m app.cli inspect-chunks data/sample_handbook.pdf --limit 8
```

改 `app/config.py` 里默认 `chunk_size` / `chunk_overlap`，再看切分变化。

自测：

- 块太大、太小分别有什么问题？

---

## 第 9 天：Embedding + Chroma

读：`app/embeddings.py`、`app/store.py`

要理解：

- Embedding 把文本变成向量；语义相近 → 向量相近
- 建库和查询必须用**同一个** Embedding 模型
- 本仓库 `local` 默认是离线字符 n-gram 哈希（免下载）；真正的同义语义更强要用神经网络 / API Embedding
- Chroma 里每条记录存：向量 + 原文 + metadata

实验：

```powershell
python -m app.cli ingest data/sample_handbook.pdf --reset
python -m app.cli stats
```

自测：

- 用户问「年假怎么请」，原文写「带薪休假申请」，为什么还能命中？

---

## 第 10 天：Similarity Search 与 Retriever

读：`app/store.py` 的 `similarity_search`、`app/retrieve.py`

要理解：

- 余弦相似度：看方向是否接近
- Top-K：只取最相关的 K 块
- Retriever 不是魔法，就是 `embed(query) + 向量检索`

实验：

```powershell
python -m app.cli ask "出差住宿上限是多少？" --mock
python -m app.cli ask "电脑多长时间会自动锁屏？" --mock
```

看 citations 的 `page` 和 `score` 是否合理。

自测：

- K=1 和 K=10 各有什么风险？

---

## 第 11 天：Prompt Construction + 带引用生成

读：`app/generate.py`、`app/pipeline.py`

要理解：

- Prompt = 系统约束 + 编号参考资料 + 用户问题
- **页码来自 metadata**，不要让模型自己编页码
- 资料不足时要承认「无法确定」

实验：打开 Streamlit，上传 PDF，提一个手册里没有的问题，看它会不会瞎编。

```powershell
streamlit run ui/streamlit_app.py
```

自测：

- 如果去掉「只能根据参考资料回答」这条约束，系统更容易出现什么问题？

---

## 第 12 天：评测 + Hybrid / Reranker（认知）

### RAG Evaluation

自己准备 8～10 个问题，记录：

| 问题 | 期望页码 | 实际命中页码 | 答案是否忠实 |
| --- | --- | --- | --- |

检索错了就调 chunk / top_k / embedding；检索对但生成错，就改 Prompt。

### Hybrid Search 解决什么？

- 向量检索：语义改写强，专有名词/编号有时弱
- 关键词（BM25）：字面匹配强，同义表达弱
- Hybrid：两路分数融合，互补

### Reranker 解决什么？

- 向量检索先宽召回（如 Top-20）——快但不够准
- Reranker（cross-encoder）对「问题+候选段」精排 —— 慢但准
- 最后只把 Top-3～5 送给 LLM

本阶段**不必实现**二者，但面试要能说清它们各自补哪块短板。

---

## 面试速答卡片

**Q: 问题和原文不完全一致，为什么还能检索到？**  
A: Embedding 把文本映射到向量空间，语义相近的文本距离更近，不必字面完全匹配。

**Q: 为什么需要 Chunking？**  
A: 控 Token；保局部语义；平衡噪声与上下文；用 size 与 overlap 按文档调节。

**Q: 引用页码从哪来？**  
A: Loader 写入 metadata → 切分继承 → Chroma 存下 → 检索带回 → UI/JSON 展示。不是模型猜的。
