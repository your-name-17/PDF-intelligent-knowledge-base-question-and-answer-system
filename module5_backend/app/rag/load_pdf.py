"""Document Loader：把 PDF 按页读成 Document 列表。

关键点不只是抽出文字，还要保留 page / source，后面引用页码全靠这里。
"""

from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from app.rag.models import Document


class LoadError(Exception):
    """PDF 读取失败。"""


def load_pdf(path: str | Path) -> list[Document]:
    """按页解析 PDF，跳过空白页。"""
    pdf_path = Path(path)
    if not pdf_path.exists():
        raise LoadError(f"找不到文件: {pdf_path}")
    if pdf_path.suffix.lower() != ".pdf":
        raise LoadError(f"目前只支持 PDF，收到的是: {pdf_path.suffix}")

    try:
        reader = PdfReader(str(pdf_path))
    except Exception as exc:  # noqa: BLE001 - 给学习项目更友好的错误
        raise LoadError(f"无法打开 PDF: {exc}") from exc

    documents: list[Document] = []
    source = pdf_path.name
    for index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        documents.append(Document(page_content=text, source=source, page=index))

    if not documents:
        raise LoadError("PDF 中没有可提取的文本（可能是扫描件，需要 OCR）")
    return documents


def load_txt(path: str | Path) -> list[Document]:
    """读取 TXT，整文件算作第 1 页。"""
    txt_path = Path(path)
    if not txt_path.exists():
        raise LoadError(f"找不到文件: {txt_path}")
    text = txt_path.read_text(encoding="utf-8").strip()
    if not text:
        raise LoadError("TXT 文件为空")
    return [Document(page_content=text, source=txt_path.name, page=1)]


def load_markdown(path: str | Path) -> list[Document]:
    """读取 Markdown，整文件算作第 1 页。"""
    md_path = Path(path)
    if not md_path.exists():
        raise LoadError(f"找不到文件: {md_path}")
    text = md_path.read_text(encoding="utf-8").strip()
    if not text:
        raise LoadError("Markdown 文件为空")
    return [Document(page_content=text, source=md_path.name, page=1)]
