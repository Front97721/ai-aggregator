"""获取模型列表接口（6.2，前端选择器数据源）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import AppError
from app.domain.capabilities.registry import assert_supported
from app.domain.router.router import _TIER_RANK, _quota_weight
from app.providers.registry import list_models
from app.schemas import ModelListResponse, ModelView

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
    for m in models:
        active = m.status == "active"
        allowed = _TIER_RANK.get(user.tier, 0) >= _TIER_RANK.get(m.min_tier, 0)
        available = active and allowed
        if not active:
            reason = "模型已下线"
        elif not allowed:
            reason = f"需要 {m.min_tier.upper()} 档位"
        else:
            reason = None
        if m.is_default and available and default_id is None:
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
        ))
    return ModelListResponse(capability=capability, defaultModelId=default_id, models=views)
