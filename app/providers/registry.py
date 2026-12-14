"""Provider 注册表：根据配置实例化真实 Provider，屏蔽具体实现类。

本项目不提供 Mock / 演示模式：
- 只有 providers.config.yaml 中登记了真实供应商（type=siliconflow*）且
  SILICONFLOW_API_KEY 已配置时，才会构造真实 Provider。
- 未配置密钥、或能力尚未接入真实供应商时，构造阶段即抛出
  PROVIDER_NOT_CONFIGURED，调用链明确失败，绝不返回模拟结果或假文件地址。

接入新供应商：实现 Provider → 在 providers.config.yaml 注册 → 本文件增加工厂分支。
"""
from __future__ import annotations

from typing import Any

from app.config import load_providers_config, siliconflow_ready
from app.providers.base import ModelInfo, Provider, ProviderError
from app.providers.siliconflow_catalog import is_valid_model_id
from app.providers.text.siliconflow_text import SiliconFlowChatProvider
from app.providers.image.siliconflow_image import SiliconFlowImageProvider
from app.providers.image.siliconflow_image_edit import SiliconFlowImageEditProvider
from app.providers.image.siliconflow_vlm import SiliconFlowVLMProvider
from app.providers.audio.siliconflow_tts import SiliconFlowTTSProvider
from app.providers.audio.siliconflow_asr import SiliconFlowASRProvider
from app.providers.video.siliconflow_video import SiliconFlowVideoProvider

# 已接入真实供应商的类型
_REAL_TYPES = (
    "siliconflow", "siliconflow-image", "siliconflow-image-edit", "siliconflow-vlm",
    "siliconflow-tts", "siliconflow-asr", "siliconflow-video",
)

_PROVIDER_CLASSES = {
    "siliconflow": SiliconFlowChatProvider,
    "siliconflow-image": SiliconFlowImageProvider,
    "siliconflow-image-edit": SiliconFlowImageEditProvider,
    "siliconflow-vlm": SiliconFlowVLMProvider,
    "siliconflow-tts": SiliconFlowTTSProvider,
    "siliconflow-asr": SiliconFlowASRProvider,
    "siliconflow-video": SiliconFlowVideoProvider,
}


def _not_configured(provider_id: str, capability: str) -> ProviderError:
    return ProviderError(
        f"能力 {capability} 的供应商 {provider_id} 未接入真实模型服务；"
        "请配置 SILICONFLOW_API_KEY 并在 providers.config.yaml 登记该能力",
        "PROVIDER_NOT_CONFIGURED",
    )


def _build_provider(provider_id: str, cfg: dict[str, Any], capability: str) -> Provider:
    sf_type = cfg.get("type")
    if sf_type not in _REAL_TYPES:
        raise _not_configured(provider_id, capability)
    if not siliconflow_ready():
        raise ProviderError(
            "尚未配置硅基流动 API Key：请在 .env 中填写 SILICONFLOW_API_KEY 后重启后端",
            "PROVIDER_NOT_CONFIGURED",
        )
    cls = _PROVIDER_CLASSES[sf_type]
    return cls(
        provider_id,
        str(cfg["model"]),
        cfg.get("cost_per_unit", 0.001),
        timeout_ms=int(cfg.get("timeout_ms", 60_000)),
    )


def get_provider(provider_id: str, capability: str | None = None) -> Provider:
    cfg_all = load_providers_config()
    cfg = cfg_all["providers"].get(provider_id)
    if not cfg:
        raise _not_configured(provider_id, capability or "")
    return _build_provider(provider_id, cfg, capability or cfg.get("capability", ""))


def get_dynamic_provider(model_id: str, capability: str = "text.chat") -> Provider | None:
    """用户「配置自定义模型」：符合官方 ID 格式且密钥就绪时动态构造真实 Provider。

    对话与文生图两类能力可动态接入；其余能力仍要求配置目录中显式登记真实模型。
    """
    if not siliconflow_ready() or not is_valid_model_id(model_id):
        return None
    if capability == "image.text2img":
        return SiliconFlowImageProvider("provider-sf-custom-image", model_id, 0.005)
    if capability == "text.chat":
        return SiliconFlowChatProvider("provider-sf-custom", model_id, 0.0005)
    return None


def list_models(capability: str) -> list[ModelInfo]:
    """列出某能力下的全部模型元数据（含已下线，由上层过滤 status）。"""
    models = load_providers_config()["models"].get(capability, [])
    return [
        ModelInfo(
            id=m["id"],
            display_name=m["display_name"],
            vendor=m["vendor"],
            capability=capability,
            cost_tier=m["cost_tier"],
            speed_tier=m["speed_tier"],
            min_tier=m["min_tier"],
            provider_id=m["provider"],
            is_default=bool(m.get("default", False)),
            status=m.get("status", "active"),
            description=m.get("description", ""),
            price_multiplier=m.get("price_multiplier"),
            tag=m.get("tag", ""),
        )
        for m in models
    ]
