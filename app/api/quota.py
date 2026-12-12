"""配额与模型偏好接口（6.2 查询配额 / 保存模型偏好）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, get_current_user
from app.database import get_db
from app.domain.billing.quota import get_quotas
from app.models import UserModelPref
from app.schemas import QuotaResponse, SavePrefRequest, SuccessResponse

router = APIRouter(prefix="/me", tags=["用户"])


@router.get("/quota", response_model=QuotaResponse, summary="查询配额")
def quota(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    tier, quotas = get_quotas(db, user.id)
    return QuotaResponse(tier=tier, quotas=quotas)


@router.put("/model-prefs", response_model=SuccessResponse, summary="保存模型偏好")
def save_pref(
    req: SavePrefRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.execute(
        select(UserModelPref).where(
            UserModelPref.user_id == user.id,
            UserModelPref.capability == req.capability,
        )
    ).scalar_one_or_none()
    if pref is None:
        pref = UserModelPref(
            user_id=user.id, capability=req.capability, model_id=req.modelId
        )
        db.add(pref)
    else:
        pref.model_id = req.modelId
    db.commit()
    return SuccessResponse()


@router.get("/model-prefs", summary="读取模型偏好")
def get_prefs(
    capability: str,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.execute(
        select(UserModelPref).where(
            UserModelPref.user_id == user.id,
            UserModelPref.capability == capability,
        )
    ).scalar_one_or_none()
    return {"capability": capability, "modelId": pref.model_id if pref else None}
