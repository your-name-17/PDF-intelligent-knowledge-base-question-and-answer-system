"""RAG 流水线中的核心数据结构。

理解这几个类型，就等于理解数据在系统里怎么流动：
Document → Chunk →（入库）→ RetrievedChunk → Answer
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Document:
    """Loader 产出：一页（或一段）原始文本 + 元数据。"""

    page_content: str
    source: str
    page: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Chunk:
    """Chunking 产出：带重叠窗口的文本块，页码从 Document 继承。"""

    chunk_id: str
    page_content: str
    source: str
    page: int
    chunk_index: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RetrievedChunk:
    """检索产出：命中块 + 相似度分数（越大越相似）。"""

    chunk_id: str
    page_content: str
    source: str
    page: int
    score: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Citation:
    """返给用户的引用依据：原文片段 + 页码。"""

    source: str
    page: int
    text: str
    score: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Answer:
    """最终问答结果。"""

    question: str
    answer: str
    citations: list[Citation] = field(default_factory=list)
    mock: bool = False

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "mock": self.mock,
        }
