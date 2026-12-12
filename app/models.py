"""SQLAlchemy ORM 模型，一一对应 schema.sql 的六张表（文档 5.1）。"""
from __future__ import annotations

from sqlalchemy import (
    BIGINT, DATETIME, DECIMAL, INT, JSON, SMALLINT, STRING, VARCHAR, Index,
    UniqueConstraint, ForeignKey, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    phone: Mapped[str | None] = mapped_column(VARCHAR(20), unique=True)
    email: Mapped[str | None] = mapped_column(VARCHAR(120), unique=True)
    password_hash: Mapped[str] = mapped_column(VARCHAR(255))
    status: Mapped[int] = mapped_column(SMALLINT, default=1)
    tier: Mapped[str] = mapped_column(VARCHAR(16), default="free")
    created_at = mapped_column(DATETIME(3), server_default=func.current_timestamp(3))


class UserQuota(Base):
    __tablename__ = "user_quotas"
    __table_args__ = (
        UniqueConstraint("user_id", "capability", name="uk_user_capability"),
    )
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    capability: Mapped[str] = mapped_column(VARCHAR(40))
    remaining: Mapped[int] = mapped_column(INT, default=0)
    reset_at = mapped_column(DATETIME(3), nullable=True)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("idx_tasks_user_created", "user_id", "created_at"),
        Index("idx_tasks_status_created", "status", "created_at"),
        Index("idx_tasks_model", "model_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    capability: Mapped[str] = mapped_column(VARCHAR(40))
    model_id: Mapped[str | None] = mapped_column(VARCHAR(64), nullable=True)
    provider_id: Mapped[str | None] = mapped_column(VARCHAR(48), nullable=True)
    status: Mapped[str] = mapped_column(VARCHAR(16))
    input: Mapped[dict] = mapped_column(JSON)
    output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_code: Mapped[str | None] = mapped_column(VARCHAR(48), nullable=True)
    quota_charged: Mapped[int] = mapped_column(INT, default=0)
    created_at = mapped_column(DATETIME(3), server_default=func.current_timestamp(3))
    finished_at = mapped_column(DATETIME(3), nullable=True)


class UsageLog(Base):
    __tablename__ = "usage_logs"
    __table_args__ = (
        Index("idx_usage_user_created", "user_id", "created_at"),
        Index("idx_usage_model", "model_id", "created_at"),
    )
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    task_id: Mapped[int | None] = mapped_column(BIGINT, ForeignKey("tasks.id"), nullable=True)
    capability: Mapped[str] = mapped_column(VARCHAR(40))
    model_id: Mapped[str | None] = mapped_column(VARCHAR(64), nullable=True)
    provider_id: Mapped[str | None] = mapped_column(VARCHAR(48), nullable=True)
    units: Mapped[int] = mapped_column(INT)
    cost: Mapped[float] = mapped_column(DECIMAL(12, 4))
    created_at = mapped_column(DATETIME(3), server_default=func.current_timestamp(3))


class UserModelPref(Base):
    __tablename__ = "user_model_prefs"
    __table_args__ = (
        UniqueConstraint("user_id", "capability", name="uk_user_capability"),
    )
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    capability: Mapped[str] = mapped_column(VARCHAR(40))
    model_id: Mapped[str] = mapped_column(VARCHAR(64))
    updated_at = mapped_column(
        DATETIME(3), server_default=func.current_timestamp(3), onupdate=func.current_timestamp(3)
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (Index("idx_chunks_file", "file_key", "chunk_index"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    file_key: Mapped[str] = mapped_column(VARCHAR(255))
    chunk_index: Mapped[int] = mapped_column(INT)
    content: Mapped[str] = mapped_column(STRING)
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)
