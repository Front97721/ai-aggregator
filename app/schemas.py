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


# ---------- 素材与作品 ----------
class AssetView(BaseModel):
    id: int
    type: str
    title: str
    url: str
    favorite: bool
    folderId: int | None = None
    source: str
    capability: str | None = None
    createdAt: datetime | None = None


class AssetStats(BaseModel):
    works: int
    favorites: int
    recent: int


class AssetListResponse(BaseModel):
    items: list[AssetView]
    stats: AssetStats
    page: int = 1
    pageSize: int = 10
    hasMore: bool = False


class CreateAssetRequest(BaseModel):
    url: str = Field(min_length=1)
    type: str = Field(pattern="^(image|video|audio|document)$")
    title: str = ""
    folderId: int | None = None


class UpdateAssetRequest(BaseModel):
    favorite: bool | None = None
    folderId: int | None = None
    title: str | None = None


class FolderView(BaseModel):
    id: int
    name: str
    count: int = 0
    createdAt: datetime | None = None


class CreateFolderRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)


# ---------- AI 助手会话 ----------
class ConversationView(BaseModel):
    id: int
    title: str
    modelId: str | None = None
    updatedAt: datetime | None = None


class ChatMessageView(BaseModel):
    id: int
    role: str
    content: str
    createdAt: datetime | None = None


class ConversationDetail(ConversationView):
    messages: list[ChatMessageView]


class CreateConversationRequest(BaseModel):
    title: str = "新对话"
    modelId: str | None = None


class AppendMessageRequest(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str
    modelId: str | None = None


# ---------- 提示词收藏 / 反馈 / 订单 / 账号 ----------
class PromptFavoriteView(BaseModel):
    id: int
    title: str
    content: str
    createdAt: datetime | None = None


class CreatePromptFavoriteRequest(BaseModel):
    title: str = ""
    content: str = Field(min_length=1)


class FeedbackView(BaseModel):
    id: int
    content: str
    contact: str | None = None
    createdAt: datetime | None = None


class CreateFeedbackRequest(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    contact: str | None = Field(default=None, max_length=120)


class OrderView(BaseModel):
    id: int
    orderNo: str
    title: str
    amount: float
    quotaGranted: int
    status: str
    createdAt: datetime | None = None


class QuotaPackView(BaseModel):
    id: str
    name: str
    quota: int
    price: float


class CreateOrderRequest(BaseModel):
    packId: str


class ChangePasswordRequest(BaseModel):
    oldPassword: str = Field(min_length=6, max_length=64)
    newPassword: str = Field(min_length=6, max_length=64)


class UserStatsView(BaseModel):
    works: int
    generations: int
    favorites: int
    quotaTotal: int


class ModelPrefItem(BaseModel):
    capability: str
    name: str
    modelId: str | None = None


# ---------- 消息中心 ----------
class NotificationView(BaseModel):
    id: int
    category: str
    title: str
    content: str
    link: str | None = None
    isRead: bool
    createdAt: datetime | None = None


class NotificationListResponse(BaseModel):
    items: list[NotificationView]
    total: int
    unreadCount: int
    page: int = 1
    pageSize: int = 20
    hasMore: bool = False


class UnreadCountResponse(BaseModel):
    unreadCount: int


# ---------- 数字人 ----------
class DigitalAvatarView(BaseModel):
    id: int
    name: str
    imageUrl: str
    videoUrl: str = ""
    durationSeconds: int = 0
    createdAt: datetime | None = None


class CreateAvatarRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    fileKey: str = Field(min_length=1)


class DigitalVoiceView(BaseModel):
    id: int
    name: str
    voiceUri: str
    createdAt: datetime | None = None


class CreateVoiceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    fileKey: str = Field(min_length=1)
    refText: str = Field(min_length=1, max_length=500)


class CreateDigitalHumanRequest(BaseModel):
    avatarId: int
    voiceUri: str = Field(min_length=1)
    voiceName: str = ""
    script: str = Field(min_length=1, max_length=2000)


class CreateDigitalHumanVoiceRequest(BaseModel):
    """语音驱动：录音/上传音频本身决定口播内容与音色。"""
    avatarId: int
    audioFileKey: str = Field(min_length=1)


class DigitalHumanJobView(BaseModel):
    id: int
    avatarId: int
    avatarUrl: str = ""
    voiceName: str = ""
    script: str
    audioUrl: str
    videoUrl: str
    status: str
    createdAt: datetime | None = None
