"""模型相关接口（6.2）：能力下的模型列表、供应商连接状态、线上模型目录。

前端下拉选择器数据源为 GET /models；/status 只返回脱敏后的密钥指纹；
/remote 拉取硅基流动线上模型供「配置自定义模型」选择。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import ERRORS, AppError
from app.config import get_settings, mask_secret, siliconflow_ready
from app.domain.capabilities.registry import assert_supported
from app.domain.router.router import _TIER_RANK, _quota_weight
from app.providers.base import ProviderError
from app.providers.registry import list_models
from app.providers.siliconflow_catalog import remote_model_ids
from app.schemas import (
    ModelListResponse,
    ModelView,
    ProviderStatusResponse,
    RemoteModelsResponse,
    SiliconFlowStatus,
)

router = APIRouter(prefix="/models", tags=["模型"])


@router.get("", response_model=ModelListResponse, summary="获取能力下的模型列表")
def get_models(
    capability: str = Query(...),
    user: CurrentUser = Depends(get_current_user),
):
    assert_supported(capability)
    models = list_models(capability)
    if not models:
        raise AppError("CAPABILITY_NOT_FOUND")

    views: list[ModelView] = []
    default_id = None
    ready = siliconflow_ready()
    for m in models:
        active = m.status == "active"
        allowed = _TIER_RANK.get(user.tier, 0) >= _TIER_RANK.get(m.min_tier, 0)
        # 未配置真实密钥时明确置灰，不展示为「可用」而暗中返回模拟结果
        available = active and allowed and ready
        if not active:
            reason = "模型已下线"
        elif not allowed:
            reason = f"需要 {m.min_tier.upper()} 档位"
        elif not ready:
            reason = "尚未配置 SILICONFLOW_API_KEY，调用会失败"
        else:
            reason = None
        if m.is_default and active and allowed and default_id is None:
            default_id = m.id
        views.append(ModelView(
            id=m.id,
            displayName=m.display_name,
            vendor=m.vendor,
            costTier=m.cost_tier,
            speedTier=m.speed_tier,
            quotaWeight=_quota_weight(m.cost_tier),
            available=available,
            availableReason=reason,
            description=m.description,
            priceMultiplier=m.price_multiplier,
            tag=m.tag or None,
        ))
    return ModelListResponse(capability=capability, defaultModelId=default_id, models=views)


@router.get("/status", response_model=ProviderStatusResponse, summary="查询模型服务连接状态（密钥脱敏）")
def get_provider_status(user: CurrentUser = Depends(get_current_user)):
    s = get_settings()
    ready = siliconflow_ready()
    if ready:
        hint = "已连接硅基流动，模型调用走真实接口"
    else:
        hint = (
            "未配置 SILICONFLOW_API_KEY：本项目不提供模拟/演示结果，"
            "模型调用会直接返回 PROVIDER_NOT_CONFIGURED 错误"
        )
    return ProviderStatusResponse(
        providerMode=s.provider_mode,
        siliconflow=SiliconFlowStatus(
            configured=ready,
            maskedKey=mask_secret(s.siliconflow_api_key),
            baseUrl=s.siliconflow_base_url,
            hint=hint,
        ),
    )


@router.get("/remote", response_model=RemoteModelsResponse, summary="拉取硅基流动线上模型目录")
async def get_remote_models(user: CurrentUser = Depends(get_current_user)):
    s = get_settings()
    if not siliconflow_ready():
        raise AppError("PROVIDER_NOT_CONFIGURED", "请先配置 SILICONFLOW_API_KEY 并开启 PROVIDER_MODE=live")
    try:
        ids = await remote_model_ids(
            s.siliconflow_api_key, s.siliconflow_base_url, s.siliconflow_timeout_ms / 1000
        )
    except ProviderError as exc:
        code = exc.code if exc.code in ERRORS else "PROVIDER_UNAVAILABLE"
        raise AppError(code) from exc
    return RemoteModelsResponse(models=ids)
