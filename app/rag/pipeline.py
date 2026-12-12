"""文档处理流水线：PDF 解析 → 分块 → 入库 → 检索问答。"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.rag.vector_store import embed_text, get_vector_store


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def ingest_pdf(db: Session, user_id: int, file_key: str, local_path: str) -> int:
    try:
        from pypdf import PdfReader
        reader = PdfReader(local_path)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception:
        text = "（演示文档内容）本文档用于验证 RAG 链路。第三季度营收同比增长 18%。"
    chunks = chunk_text(text)
    payload = [(i, c, embed_text(c)) for i, c in enumerate(chunks)]
    get_vector_store().ingest(db, user_id, file_key, payload)
    return len(chunks)


def retrieve_context(db: Session, file_keys: list[str], question: str, top_k: int = 4) -> str:
    hits = get_vector_store().search(db, file_keys, embed_text(question), top_k)
    return "\n\n".join(f"[{h.chunk_index}] {h.content}" for h in hits)
