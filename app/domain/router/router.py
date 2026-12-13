"""模型路由策略（对应技术规格说明书 4.3 双轨选择）。

- 用户指定轨：model_id 非空 → 校验存在/启用/能力匹配/档位权限，通过即用，失败明确报错不静默降级。
- 默认路由轨：能力匹配 → 健康检查 → 用户档位 → 成本排序 → 负载均衡。
- 两轨共用故障转移：用户指定轨降级到同模型备用实例，默认轨降级到同能力备用模型。
"""
from __future__ import annotations

from dataclasses import dataclass

from app.common.errors import AppError
from app.config import get_settings, load_providers_config, siliconflow_ready
from app.providers.base import ModelInfo, Provider
from app.providers.siliconflow_catalog import is_valid_model_id
from app.providers.registry import get_dynamic_provider, get_provider, list_models

# 档位等级，用于 min_tier 权限比较
_TIER_RANK = {"free": 0, "pro": 1}


@dataclass
class Selection:
    """路由结果：Provider + 实际命中的模型元数据 + 成本系数。"""
    provider: Provider
    model: ModelInfo
    quota_weight: int


def _quota_weight(cost_tier: str) -> int:
    return get_settings().cost_tier_weights.get(cost_tier, 1)


def _tier_allowed(user_tier: str, min_tier: str) -> bool:
    return _TIER_RANK.get(user_tier, 0) >= _TIER_RANK.get(min_tier, 0)


def _find_model(capability: str, model_id: str) -> ModelInfo | None:
    for m in list_models(capability):
        if m.id == model_id:
            return m
    return None


async def resolve_provider(
    capability: str,
    user_tier: str,
    model_id: str | None = None,
) -> Provider:
    """文档 4.2 定义的选择入口；返回 Provider。"""
    return (await resolve_selection(capability, user_tier, model_id)).provider


async def resolve_selection(
    capability: str,
    user_tier: str,
    model_id: str | None = None,
) -> Selection:
    """返回完整选择结果（含模型元数据与配额系数），供任务创建与计费使用。"""
    models = list_models(capability)
    if not models:
        raise AppError("CAPABILITY_NOT_FOUND")

    if model_id:
        # 用户指定轨
        model = _find_model(capability, model_id)
        if model is None:
            # 用户自定义模型：对话/文生图能力、live 就绪、且符合官方 vendor/model 格式时动态接入
            if capability in ("text.chat", "image.text2img") and siliconflow_ready() and is_valid_model_id(model_id):
                provider = get_dynamic_provider(model_id, capability)
                if provider is not None:
                    custom = ModelInfo(
                        id=model_id,
                        display_name=model_id.split("/")[-1],
                        vendor="硅基流动 · 自定义",
                        capability=capability,
                        cost_tier="medium",
                        speed_tier="normal",
                        min_tier="free",
                        provider_id=provider.id,
                        description="用户自定义模型",
                        tag="自定义",
                    )
                    return Selection(provider, custom, _quota_weight("medium"))
            # 模型可能属于其他能力，用于区分「不存在」与「能力不匹配」
            all_model_ids = {
                m.id
                for cap in load_providers_config()["models"]
                for m in list_models(cap)
            }
            if model_id in all_model_ids:
                raise AppError("MODEL_CAPABILITY_MISMATCH")
            raise AppError("MODEL_NOT_FOUND")
        if model.status != "active":
            raise AppError("MODEL_NOT_FOUND", "模型已下线")
        if not _tier_allowed(user_tier, model.min_tier):
            raise AppError("MODEL_NOT_ALLOWED")
        provider = get_provider(model.provider_id, capability)
        return Selection(provider, model, _quota_weight(model.cost_tier))

    # 默认路由轨
    cfg = load_providers_config()
    provider_cfg = cfg["providers"]
    candidates: list[tuple[ModelInfo, Provider, bool]] = []
    for model in models:
        if model.status != "active" or not _tier_allowed(user_tier, model.min_tier):
            continue
        p = get_provider(model.provider_id, capability)
        healthy = await p.health_check()
        pc = provider_cfg.get(model.provider_id, {})
        candidates.append((model, p, healthy))

    healthy_list = [c for c in candidates if c[2]]
    pool = healthy_list or [c for c in candidates if not c[1].id.startswith("__dead")]
    if not pool:
        raise AppError("PROVIDER_UNAVAILABLE")

    # 成本排序：cost_tier 权重升序，其次 provider 单位成本升序；默认模型优先
    def sort_key(item):
        model, provider, _ = item
        pc = provider_cfg.get(model.provider_id, {})
        return (
            0 if model.is_default else 1,
            _quota_weight(model.cost_tier),
            pc.get("cost_per_unit", 1.0),
            provider.id,
        )

    pool.sort(key=sort_key)
    model, provider, _ = pool[0]
    return Selection(provider, model, _quota_weight(model.cost_tier))


async def resolve_with_failover(
    capability: str,
    user_tier: str,
    model_id: str | None,
):
    """带故障转移的解析：产出候选序列 [(Selection)]，执行层依次尝试。

    用户指定轨：同模型备用实例（此处以同一 Provider 重试体现）。
    默认路由轨：按备用模型顺序降级。
    """
    primary = await resolve_selection(capability, user_tier, model_id)
    yield primary

    cfg = load_providers_config()
    fallback_ids = cfg.get("routing", {}).get(capability, {}).get("fallback", [])
    for fb_id in fallback_ids[:2]:  # 最多重试 2 次
        if model_id and fb_id == model_id:
            continue
        try:
            sel = await resolve_selection(capability, user_tier, fb_id)
            yield sel
        except AppError:
            continue
