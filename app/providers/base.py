"""Provider 抽象层核心定义（对应技术规格说明书 4.2）。

所有模型调用必须经过统一接口，这是「供应商可替换」的落点。
业务代码禁止直连供应商 SDK。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Literal

Capability = Literal[
    "text.chat", "text.embed",
    "image.generate", "image.edit",
    "audio.asr", "audio.tts",
    "document.parse",
]


@dataclass
class ProviderInput:
    prompt: str | None = None
    messages: list[dict[str, Any]] = field(default_factory=list)
    files: list[str] = field(default_factory=list)   # 对象存储 fileKey
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProviderOutput:
    text: str | None = None
    files: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    units: int = 0
    latency_ms: float = 0.0


class Provider(ABC):
    id: str
    capability: Capability
    cost_per_unit: float

    @abstractmethod
    async def health_check(self) -> bool:
        """健康检查，供路由剔除不健康实例。"""
        ...

    @abstractmethod
    async def execute(self, inp: ProviderInput) -> ProviderOutput:
        """同步执行一次模型调用。"""
        ...

    async def execute_stream(self, inp: ProviderInput) -> AsyncIterator[str]:
        """流式输出；不支持的 Provider 抛 NotImplementedError。"""
        raise NotImplementedError
        yield  # pragma: no cover - 使函数成为异步生成器


@dataclass
class ModelInfo:
    """用户可见的逻辑模型，与具体 Provider 解耦。"""
    id: str                 # model_id，接口与前端只认这个
    display_name: str       # 前端展示名
    vendor: str             # 厂商名
    capability: str         # 业务能力标识（如 image.text2img）
    cost_tier: Literal["low", "medium", "high"]
    speed_tier: Literal["fast", "normal"]
    min_tier: str           # 用户档位门槛 free / pro
    provider_id: str        # 映射到的 Provider
    is_default: bool = False
    status: str = "active"
    description: str = ""
    # 下拉选择器展示用：平台配额倍率与运营标签（限时免费 / 订阅优先 / 夜间限时）
    price_multiplier: float | None = None
    tag: str = ""


class ProviderError(Exception):
    """Provider 调用失败的统一异常，供故障转移识别。"""

    def __init__(self, message: str, code: str = "PROVIDER_UNAVAILABLE"):
        super().__init__(message)
        self.code = code
