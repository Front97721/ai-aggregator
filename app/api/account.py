"""「我的」页二级功能接口：统计、订单/支付、提示词收藏、反馈、账号安全、模型偏好。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from passlib.context import CryptContext
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import AppError
from app.database import get_db
from app.domain.billing.quota import grant_quota
from app.domain.capabilities.registry import SUPPORTED_CAPABILITIES
from app.domain.notifications.service import notify_quota_granted
from app.models import (
    Asset, Feedback, Order, PromptFavorite, Task, User, UserModelPref, UserQuota,
)
from app.schemas import (
    ChangePasswordRequest, CreateFeedbackRequest, CreateOrderRequest,
    CreatePromptFavoriteRequest, FeedbackView, ModelPrefItem, OrderView,
    PromptFavoriteView, QuotaPackView, SuccessResponse, UserStatsView,
)

router = APIRouter(prefix="/me", tags=["用户"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

QUOTA_PACKS: list[dict] = [
    {"id": "pack_300", "name": "体验包 · 300 次", "quota": 300, "price": 9.9},
    {"id": "pack_1000", "name": "标准包 · 1000 次", "quota": 1000, "price": 29.9},
    {"id": "pack_3000", "name": "专业包 · 3000 次", "quota": 3000, "price": 79.9},
]


@router.get("/stats", response_model=UserStatsView, summary="我的页统计（作品/生成次数/收藏/额度）")
def user_stats(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    works = db.execute(
        select(func.count()).select_from(Asset).where(Asset.user_id == user.id)
    ).scalar() or 0
    generations = db.execute(
        select(func.count()).select_from(Task).where(
            Task.user_id == user.id, Task.status == "succeeded"
        )
    ).scalar() or 0
    asset_fav = db.execute(
        select(func.count()).select_from(Asset).where(
            Asset.user_id == user.id, Asset.favorite.is_(True)
        )
    ).scalar() or 0
    prompt_fav = db.execute(
        select(func.count()).select_from(PromptFavorite).where(
            PromptFavorite.user_id == user.id
        )
    ).scalar() or 0
    quota_total = db.execute(
        select(func.coalesce(func.sum(UserQuota.remaining), 0)).where(
            UserQuota.user_id == user.id
        )
    ).scalar() or 0
    return UserStatsView(
        works=int(works), generations=int(generations),
        favorites=int(asset_fav + prompt_fav), quotaTotal=int(quota_total),
    )


@router.get("/quota-packs", response_model=list[QuotaPackView], summary="可购买的额度包")
def quota_packs(user: CurrentUser = Depends(get_current_user)):
    return [QuotaPackView(**p) for p in QUOTA_PACKS]


@router.get("/orders", response_model=list[OrderView], summary="订单记录")
def list_orders(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Order).where(Order.user_id == user.id).order_by(Order.id.desc())
    ).scalars().all()
    return [
        OrderView(
            id=r.id, orderNo=r.order_no, title=r.title, amount=float(r.amount),
            quotaGranted=r.quota_granted, status=r.status, createdAt=r.created_at,
        )
        for r in rows
    ]


@router.post("/orders", response_model=OrderView, summary="补充额度（创建订单并发放额度）")
def create_order(
    req: CreateOrderRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pack = next((p for p in QUOTA_PACKS if p["id"] == req.packId), None)
    if not pack:
        raise AppError("INVALID_PARAMS", "额度包不存在")
    order = Order(
        user_id=user.id,
        order_no="A" + uuid.uuid4().hex[:14].upper(),
        title=pack["name"],
        amount=pack["price"],
        quota_granted=pack["quota"],
        status="paid",
    )
    db.add(order)
    grant_quota(db, user.id, pack["quota"])
    notify_quota_granted(db, user.id, pack["quota"], order.order_no)
    db.commit()
    db.refresh(order)
    return OrderView(
        id=order.id, orderNo=order.order_no, title=order.title,
        amount=float(order.amount), quotaGranted=order.quota_granted,
        status=order.status, createdAt=order.created_at,
    )


# ---------- 提示词收藏 ----------
@router.get("/prompt-favorites", response_model=list[PromptFavoriteView], summary="提示词收藏列表")
def list_prompt_favorites(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(PromptFavorite).where(PromptFavorite.user_id == user.id)
        .order_by(PromptFavorite.id.desc())
    ).scalars().all()
    return [
        PromptFavoriteView(id=r.id, title=r.title, content=r.content, createdAt=r.created_at)
        for r in rows
    ]


@router.post("/prompt-favorites", response_model=PromptFavoriteView, summary="收藏提示词")
def add_prompt_favorite(
    req: CreatePromptFavoriteRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = PromptFavorite(
        user_id=user.id, title=req.title.strip() or req.content.strip()[:30],
        content=req.content.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return PromptFavoriteView(id=row.id, title=row.title, content=row.content, createdAt=row.created_at)


@router.delete("/prompt-favorites/{fav_id}", response_model=SuccessResponse, summary="删除提示词收藏")
def delete_prompt_favorite(
    fav_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(PromptFavorite, fav_id)
    if not row or row.user_id != user.id:
        raise AppError("INVALID_PARAMS", "收藏不存在")
    db.delete(row)
    db.commit()
    return SuccessResponse()


# ---------- 帮助与反馈 ----------
@router.get("/feedback", response_model=list[FeedbackView], summary="我的反馈记录")
def list_feedback(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Feedback).where(Feedback.user_id == user.id).order_by(Feedback.id.desc())
    ).scalars().all()
    return [
        FeedbackView(id=r.id, content=r.content, contact=r.contact, createdAt=r.created_at)
        for r in rows
    ]


@router.post("/feedback", response_model=FeedbackView, summary="提交反馈")
def add_feedback(
    req: CreateFeedbackRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = Feedback(user_id=user.id, content=req.content.strip(), contact=(req.contact or "").strip() or None)
    db.add(row)
    db.commit()
    db.refresh(row)
    return FeedbackView(id=row.id, content=row.content, contact=row.contact, createdAt=row.created_at)


# ---------- 账号安全 ----------
@router.post("/password", response_model=SuccessResponse, summary="修改密码")
def change_password(
    req: ChangePasswordRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(User, user.id)
    if not row:
        raise AppError("AUTH_REQUIRED")
    if not pwd_context.verify(req.oldPassword, row.password_hash):
        raise AppError("INVALID_CREDENTIALS", "原密码不正确")
    if req.oldPassword == req.newPassword:
        raise AppError("INVALID_PARAMS", "新密码不能与原密码相同")
    row.password_hash = pwd_context.hash(req.newPassword)
    db.commit()
    return SuccessResponse()


# ---------- 模型偏好总览 ----------
@router.get("/model-prefs/all", response_model=list[ModelPrefItem], summary="全部能力的模型偏好")
def all_model_prefs(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(UserModelPref).where(UserModelPref.user_id == user.id)
    ).scalars().all()
    pref_map = {r.capability: r.model_id for r in rows}
    return [
        ModelPrefItem(capability=cap, name=name, modelId=pref_map.get(cap))
        for cap, name in SUPPORTED_CAPABILITIES.items()
    ]
