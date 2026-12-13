"""Pydantic 请求/响应模型，对应技术规格说明书 6.2 的 JSON 结构。"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------- 认证 ----------
_PHONE_PATTERN = r"^1[3-9]\d{9}$"
_EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class LoginRequest(BaseModel):
    phone: str | None = Field(default=None, pattern=_PHONE_PATTERN)
    email: str | None = Field(default=None, pattern=_EMAIL_PATTERN)
    password: str = Field(min_length=6, max_length=64)


class UserView(BaseModel):
    userId: int
    phone: str | None = None
    email: str | None = None
    tier: str = "free"
    createdAt: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expiresIn: int = 0
    user: UserView | None = None


class RegisterRequest(BaseModel):
    phone: str | None = Field(default=None, pattern=_PHONE_PATTERN)
    email: str | None = Field(default=None, pattern=_EMAIL_PATTERN)
    password: str = Field(min_length=6, max_length=64)


# ---------- 模型列表 ----------
class ModelView(BaseModel):
    id: str
    displayName: str
    vendor: str
    costTier: Literal["low", "medium", "high"]
    speedTier: Literal["fast", "normal"]
    quotaWeight: int
    available: bool
    availableReason: str | None = None
    description: str | None = None
    priceMultiplier: float | None = None   # 下拉选择器右侧倍率，如 0.15x
    tag: str | None = None                 # 运营标签：限时免费 / 订阅优先 / 夜间限时


class ModelListResponse(BaseModel):
    capability: str
    defaultModelId: str | None = None
    models: list[ModelView]


# ---------- 供应商状态与线上模型目录 ----------
class SiliconFlowStatus(BaseModel):
    configured: bool
    maskedKey: str = ""        # 仅 sk-****后四位，绝不返回完整密钥
    baseUrl: str
    hint: str = ""


class ProviderStatusResponse(BaseModel):
    providerMode: str
    siliconflow: SiliconFlowStatus


class RemoteModelsResponse(BaseModel):
    provider: str = "siliconflow"
    models: list[str]
    cached: bool = False


# ---------- 任务 ----------
class TaskInput(BaseModel):
    prompt: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    files: list[str] = Field(default_factory=list)
    question: str | None = None
    fileKey: str | None = None
    language: str | None = None


class CreateTaskRequest(BaseModel):
    capability: str
    modelId: str | None = None
    input: TaskInput
    async_mode: bool = Field(default=True, alias="async")

    model_config = {"populate_by_name": True}


class CreateTaskResponse(BaseModel):
    taskId: str
    status: str
    modelId: str | None = None
    quotaCharged: int = 0
    estimatedSeconds: int = 20


class TaskView(BaseModel):
    taskId: str
    status: str
    capability: str
    modelId: str | None = None
    providerId: str | None = None
    output: dict[str, Any] | None = None
    errorCode: str | None = None
    createdAt: datetime | None = None
    finishedAt: datetime | None = None


# ---------- 对话 ----------
class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    modelId: str | None = None
    stream: bool = True


# ---------- 配额 ----------
class QuotaView(BaseModel):
    capability: str
    remaining: int
    resetAt: datetime | None = None


class QuotaResponse(BaseModel):
    tier: str
    quotas: list[QuotaView]


# ---------- 模型偏好 ----------
class SavePrefRequest(BaseModel):
    capability: str
    modelId: str


class SuccessResponse(BaseModel):
    success: bool = True


# ---------- 文件上传 ----------
class UploadResponse(BaseModel):
    fileKey: str
    url: str
