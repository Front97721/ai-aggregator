"""RAG 向量检索（对应技术规格说明书 5.3）。

统一封装 VectorStore 接口，阶段一（MVP）用本地 NumPy 余弦相似度，
阶段二切阿里云 AnalyticDB for MySQL 时只需替换实现类。
切换由配置 vector_backend: local | analyticdb 决定，业务代码不动。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import DocumentChunk


@dataclass
class Hit:
    chunk_index: int
    content: str
    score: float


class VectorStore(ABC):
    @abstractmethod
    def search(
        self, db: Session, file_keys: list[str], query_embedding: list[float], top_k: int = 4
    ) -> list[Hit]: ...

    @abstractmethod
    def ingest(
        self, db: Session, user_id: int, file_key: str, chunks: list[tuple[int, str, list[float]]]
    ) -> None: ...


class LocalVectorStore(VectorStore):
    """阶段一：从 MySQL 加载 embedding（JSON），内存算余弦相似度。"""

    def ingest(self, db, user_id, file_key, chunks):
        for idx, content, embedding in chunks:
            db.add(DocumentChunk(
                user_id=user_id, file_key=file_key, chunk_index=idx,
                content=content, embedding=embedding,
            ))
        db.flush()

    def search(self, db, file_keys, query_embedding, top_k=4):
        rows = db.execute(
            select(DocumentChunk).where(DocumentChunk.file_key.in_(file_keys))
        ).scalars().all()
        if not rows:
            return []
        q = np.asarray(query_embedding, dtype=float)
        q_norm = np.linalg.norm(q) or 1.0
        scored: list[Hit] = []
        for r in rows:
            if not r.embedding:
                continue
            v = np.asarray(r.embedding, dtype=float)
            v_norm = np.linalg.norm(v) or 1.0
            score = float(np.dot(q, v) / (q_norm * v_norm))
            scored.append(Hit(r.chunk_index, r.content, score))
        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:top_k]


class AnalyticDBVectorStore(VectorStore):
    """阶段二占位：兼容 MySQL 协议，SQL 内做近似最近邻检索。

    生产实现：用 AnalyticDB 的向量索引列与 ANN 函数替代内存计算。
    此处保留接口一致，切换不影响上层调用。
    """

    def ingest(self, db, user_id, file_key, chunks):
        raise NotImplementedError("AnalyticDB 向量写入需在生产接入 AnalyticDB 实例后实现")

    def search(self, db, file_keys, query_embedding, top_k=4):
        raise NotImplementedError("AnalyticDB ANN 检索需在生产接入 AnalyticDB 实例后实现")


def get_vector_store() -> VectorStore:
    backend = get_settings().vector_backend
    if backend == "analyticdb":
        return AnalyticDBVectorStore()
    return LocalVectorStore()


def embed_text(text: str) -> list[float]:
    """演示用确定性伪 embedding；生产替换为厂商 embedding API（text.embed）。"""
    import hashlib
    import struct

    dims = 32
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    vals = [
        struct.unpack(">f", digest[i:i + 4])[0] for i in range(0, dims * 4, 4)
    ]
    norm = np.linalg.norm(vals) or 1.0
    return [float(v / norm) for v in vals]
