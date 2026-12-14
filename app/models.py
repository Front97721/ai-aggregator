"""SQLAlchemy ORM 模型，一一对应 schema.sql 的六张表（文档 5.1）。"""
from __future__ import annotations

from sqlalchemy import (
    BIGINT, BOOLEAN, DATETIME, DECIMAL, INT, JSON, SMALLINT, TEXT, VARCHAR, Index,
    UniqueConstraint, ForeignKey, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.mysql import DATETIME as MySQLDateTime

from app.database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    phone: Mapped[str | None] = mapped_column(VARCHAR(20), unique=True)
    email: Mapped[str | None] = mapped_column(VARCHAR(120), unique=True)
    password_hash: Mapped[str] = mapped_column(VARCHAR(255))
    status: Mapped[int] = mapped_column(SMALLINT, default=1)
    tier: Mapped[str] = mapped_column(VARCHAR(16), default="free")
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


class UserQuota(Base):
    __tablename__ = "user_quotas"
    __table_args__ = (
        UniqueConstraint("user_id", "capability", name="uk_user_capability"),
    )
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    capability: Mapped[str] = mapped_column(VARCHAR(40))
    remaining: Mapped[int] = mapped_column(INT, default=0)
    reset_at = mapped_column(MySQLDateTime(fsp=3), nullable=True)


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
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))
    finished_at = mapped_column(MySQLDateTime(fsp=3), nullable=True)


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
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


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
        MySQLDateTime(fsp=3), server_default=func.current_timestamp(3), onupdate=func.current_timestamp(3)
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (Index("idx_chunks_file", "file_key", "chunk_index"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    file_key: Mapped[str] = mapped_column(VARCHAR(255))
    chunk_index: Mapped[int] = mapped_column(INT)
    content: Mapped[str] = mapped_column(TEXT)
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)


# ---------- 素材与作品（「素材与作品」页） ----------
class AssetFolder(Base):
    __tablename__ = "asset_folders"
    __table_args__ = (Index("idx_folders_user", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(VARCHAR(64))
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


class Asset(Base):
    """作品/素材：生成结果与用户上传都登记在这里，支撑素材页筛选、收藏与文件夹。"""
    __tablename__ = "assets"
    __table_args__ = (Index("idx_assets_user_created", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    task_id: Mapped[int | None] = mapped_column(BIGINT, ForeignKey("tasks.id"), nullable=True)
    capability: Mapped[str | None] = mapped_column(VARCHAR(40), nullable=True)
    type: Mapped[str] = mapped_column(VARCHAR(16))           # image / video / audio / document
    title: Mapped[str] = mapped_column(VARCHAR(255), default="")
    url: Mapped[str] = mapped_column(VARCHAR(1024))
    favorite: Mapped[bool] = mapped_column(BOOLEAN, default=False)
    folder_id: Mapped[int | None] = mapped_column(BIGINT, ForeignKey("asset_folders.id"), nullable=True)
    source: Mapped[str] = mapped_column(VARCHAR(16), default="generated")  # generated / upload
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


# ---------- AI 助手会话（「AI 助手」页 → 历史） ----------
class ChatConversation(Base):
    __tablename__ = "chat_conversations"
    __table_args__ = (Index("idx_conv_user_updated", "user_id", "updated_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(VARCHAR(120), default="新对话")
    model_id: Mapped[str | None] = mapped_column(VARCHAR(64), nullable=True)
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))
    updated_at = mapped_column(
        MySQLDateTime(fsp=3), server_default=func.current_timestamp(3),
        onupdate=func.current_timestamp(3),
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index("idx_msg_conv", "conversation_id", "id"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    conversation_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("chat_conversations.id"))
    role: Mapped[str] = mapped_column(VARCHAR(16))
    content: Mapped[str] = mapped_column(TEXT)
    provider_id: Mapped[str | None] = mapped_column(VARCHAR(48), nullable=True)
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


# ---------- 提示词收藏 / 反馈 / 订单（「我的」页二级功能） ----------
class PromptFavorite(Base):
    __tablename__ = "prompt_favorites"
    __table_args__ = (Index("idx_prompt_user_created", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(VARCHAR(120), default="")
    content: Mapped[str] = mapped_column(TEXT)
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


class Feedback(Base):
    __tablename__ = "feedbacks"
    __table_args__ = (Index("idx_feedback_user_created", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    content: Mapped[str] = mapped_column(TEXT)
    contact: Mapped[str | None] = mapped_column(VARCHAR(120), nullable=True)
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


class Order(Base):
    """额度补充订单（订单记录 / 支付管理）。本地为真实落库的额度包发放记录。"""
    __tablename__ = "orders"
    __table_args__ = (Index("idx_orders_user_created", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    order_no: Mapped[str] = mapped_column(VARCHAR(40), unique=True)
    title: Mapped[str] = mapped_column(VARCHAR(64))
    amount: Mapped[float] = mapped_column(DECIMAL(10, 2))
    quota_granted: Mapped[int] = mapped_column(INT)
    status: Mapped[str] = mapped_column(VARCHAR(16), default="paid")
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


# ---------- 数字人：形象克隆 / 声音克隆 / 数字人视频 ----------
class DigitalAvatar(Base):
    __tablename__ = "digital_avatars"
    __table_args__ = (Index("idx_avatar_user_created", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(VARCHAR(64))
    image_url: Mapped[str] = mapped_column(VARCHAR(1024))
    # 形象克隆的输入素材：用户拍摄的正面视频（MP4/MOV）
    video_url: Mapped[str] = mapped_column(VARCHAR(1024), default="")
    duration_seconds: Mapped[int] = mapped_column(INT, default=0)
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


class DigitalVoice(Base):
    __tablename__ = "digital_voices"
    __table_args__ = (Index("idx_voice_user_created", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(VARCHAR(64))
    voice_uri: Mapped[str] = mapped_column(VARCHAR(255))
    ref_text: Mapped[str] = mapped_column(TEXT)
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


# ---------- 消息中心：由真实业务事件写入（生成完成、额度变动等） ----------
class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("idx_notif_user_created", "user_id", "created_at"),
        Index("idx_notif_user_read", "user_id", "is_read"),
    )
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(VARCHAR(24), default="system")  # task / quota / system
    title: Mapped[str] = mapped_column(VARCHAR(120))
    content: Mapped[str] = mapped_column(TEXT)
    link: Mapped[str | None] = mapped_column(VARCHAR(255), nullable=True)
    is_read: Mapped[bool] = mapped_column(BOOLEAN, default=False)
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))


class DigitalHumanJob(Base):
    __tablename__ = "digital_human_jobs"
    __table_args__ = (Index("idx_dh_user_created", "user_id", "created_at"),)
    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("users.id"))
    avatar_id: Mapped[int] = mapped_column(BIGINT, ForeignKey("digital_avatars.id"))
    voice_name: Mapped[str] = mapped_column(VARCHAR(64), default="")
    voice_uri: Mapped[str] = mapped_column(VARCHAR(255))
    script: Mapped[str] = mapped_column(TEXT)
    audio_url: Mapped[str] = mapped_column(VARCHAR(1024))
    video_url: Mapped[str] = mapped_column(VARCHAR(1024))
    status: Mapped[str] = mapped_column(VARCHAR(16), default="succeeded")
    created_at = mapped_column(MySQLDateTime(fsp=3), server_default=func.current_timestamp(3))
