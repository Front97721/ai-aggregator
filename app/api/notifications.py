"""消息中心接口（创作页铃铛 → 消息中心）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, get_current_user
from app.database import get_db
from app.models import Notification
from app.schemas import (
    NotificationListResponse, NotificationView, SuccessResponse, UnreadCountResponse,
)

router = APIRouter(prefix="/me/notifications", tags=["消息"])


def _to_view(row: Notification) -> NotificationView:
    return NotificationView(
        id=row.id,
        category=row.category,
        title=row.title,
        content=row.content,
        link=row.link,
        isRead=bool(row.is_read),
        createdAt=row.created_at,
    )


@router.get("", response_model=NotificationListResponse, summary="消息列表")
def list_notifications(
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=50),
    category: str | None = Query(default=None),
    unread: bool = Query(default=False),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conditions = [Notification.user_id == user.id]
    if category:
        conditions.append(Notification.category == category)
    if unread:
        conditions.append(Notification.is_read.is_(False))

    total = db.execute(
        select(func.count()).select_from(Notification).where(*conditions)
    ).scalar() or 0
    unread_count = db.execute(
        select(func.count()).select_from(Notification).where(
            Notification.user_id == user.id, Notification.is_read.is_(False)
        )
    ).scalar() or 0

    rows = db.execute(
        select(Notification)
        .where(*conditions)
        .order_by(Notification.id.desc())
        .offset((page - 1) * pageSize)
        .limit(pageSize)
    ).scalars().all()

    return NotificationListResponse(
        items=[_to_view(r) for r in rows],
        total=int(total),
        unreadCount=int(unread_count),
        page=page,
        pageSize=pageSize,
        hasMore=page * pageSize < int(total),
    )


@router.get("/unread-count", response_model=UnreadCountResponse, summary="未读数量")
def unread_count(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    count = db.execute(
        select(func.count()).select_from(Notification).where(
            Notification.user_id == user.id, Notification.is_read.is_(False)
        )
    ).scalar() or 0
    return UnreadCountResponse(unreadCount=int(count))


@router.post("/read-all", response_model=SuccessResponse, summary="全部标记已读")
def mark_all_read(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return SuccessResponse()


@router.post("/{notification_id}/read", response_model=SuccessResponse, summary="标记单条已读")
def mark_read(
    notification_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(Notification, notification_id)
    if row and row.user_id == user.id and not row.is_read:
        row.is_read = True
        db.commit()
    return SuccessResponse()
