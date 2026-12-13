"""Provider 注册表：根据配置实例化 Provider，屏蔽具体实现类。

接入新供应商：实现 Provider → 在 providers.config.yaml 注册 → 本文件增加工厂分支。
"""
from __future__ import annotations

from typing import Any

from app.config import load_providers_config, siliconflow_ready
from app.providers.base import ModelInfo, Provider
from app.providers.siliconflow_catalog import is_valid_model_id
from app.providers.text.siliconflow_text import SiliconFlowChatProvider
from app.providers.image.siliconflow_image import SiliconFlowImageProvider

from app.providers.text.mock_text import MockTextProvider
from app.providers.image.mock_image import MockImageProvider
from app.providers.audio.mock_audio import MockAsrProvider
from app.providers.document.mock_document import MockPdfQaProvider, MockPptProvider


# provider_id → 构造参数（真实实现在此替换为厂商 SDK 实例）
_PROVIDER_BUILDERS: dict[str, Any] = {
    "provider-x-turbo": lambda c: MockTextProvider("provider-x-turbo", c["cost_per_unit"], 100),
    "provider-x-max": lambda c: MockTextProvider("provider-x-max", c["cost_per_unit"], 600, fail_rate=0.02),
    "provider-y": lambda c: MockTextProvider("provider-y", c["cost_per_unit"], 300),
    "provider-a-pro": lambda c: MockImageProvider("provider-a-pro", c["cost_per_unit"], 900),
    "provider-b-lite": lambda c: MockImageProvider("provider-b-lite", c["cost_per_unit"], 400),
    "provider-d-asr": lambda c: MockAsrProvider("provider-d-asr", c["cost_per_unit"], 500),
    "provider-e-ppt": lambda c: MockPptProvider("provider-e-ppt", c["cost_per_unit"], 1000),
}

# 文档能力标识 → Provider 实现类（用于多能力共用同一 provider 时按任务能力构造）
_DOC_BUILDERS: dict[str, Any] = {
    "document.pdf_qa": lambda c: MockPdfQaProvider(c.get("id", "provider-doc"), c.get("cost_per_unit", 0.01)),
    "document.ppt_gen": lambda c: MockPptProvider(c.get("id", "provider-doc"), c.get("cost_per_unit", 0.02)),
}


def _build_provider(provider_id: str, cfg: dict[str, Any], capability: str) -> Provider:
    # 文档能力优先用专用 Provider（文档问答/PPT），保证 RAG 上下文与文件交付语义正确
    if capability in _DOC_BUILDERS:
        builder = _DOC_BUILDERS[capability]
        doc_cfg = dict(cfg)
        doc_cfg["id"] = provider_id
        return builder(doc_cfg)
    # 硅基流动：仅在 live + 已配置密钥时走真实调用，否则自动回退 Mock（无密钥也能跑通全部流程）
    sf_type = cfg.get("type")
    if sf_type in ("siliconflow", "siliconflow-image"):
        cost = cfg.get("cost_per_unit", 0.001)
        if siliconflow_ready():
            cls = SiliconFlowImageProvider if sf_type == "siliconflow-image" else SiliconFlowChatProvider
            return cls(
                provider_id, str(cfg["model"]), cost,
                timeout_ms=int(cfg.get("timeout_ms", 60_000)),
            )
        return (
            MockImageProvider(provider_id, cost, 600)
            if sf_type == "siliconflow-image" else MockTextProvider(provider_id, cost, 200)
        )
    builder = _PROVIDER_BUILDERS.get(provider_id)
    if builder is None:
        # 兜底：按能力给一个通用 Mock，保证任何配置都能跑通
        return MockTextProvider(provider_id, cfg.get("cost_per_unit", 0.001))
    return builder(cfg)


def get_provider(provider_id: str, capability: str | None = None) -> Provider:
    cfg_all = load_providers_config()
    cfg = cfg_all["providers"].get(provider_id, {"cost_per_unit": 0.001})
    return _build_provider(provider_id, cfg, capability or cfg.get("capability", ""))


def get_dynamic_provider(model_id: str, capability: str = "text.chat") -> Provider | None:
    """用户「配置自定义模型」：符合官方 ID 格式且 live 就绪时动态构造真实 Provider。

    对话与文生图两类能力可动态接入；其余能力仍要求配置目录中显式登记模型。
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
