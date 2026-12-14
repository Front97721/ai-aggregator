"""计费与配额（对应技术规格说明书 4.6）。

配额先行：任务创建时预扣，成功结算，失败/审核拒绝回滚。
不同模型按 cost_tier 系数扣减。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.config import get_settings
from app.models import Task, UsageLog, User, UserQuota

# 新用户初始配额：覆盖截图中的全部真实能力
DEFAULT_QUOTAS: dict[str, int] = {
    "text.chat": 1000,
    "text.prompt": 500,
    "text.rewrite": 500,
    "text.summary": 500,
    "code.helper": 500,
    "code.bugfix": 500,
    "code.sql": 500,
    "image.text2img": 100,
    "image.img2img": 80,
    "image.outpaint": 80,
    "image.matte": 80,
    "image.skewer": 200,
    "video.text2video": 20,
    "video.img2video": 20,
    "video.subtitle": 50,
    "audio.tts": 100,
    "document.pdf_qa": 100,
    "text.copywriting": 500,
    "text.travel": 200,
    "image.avatar_clone": 30,
    "audio.voice_clone": 20,
    "video.digital_human": 20,
}


def ensure_user_quotas(db: Session, user_id: int) -> None:
    """为历史用户补齐新增能力的配额行（只补缺失项，不覆盖已有余额）。"""
    rows = db.execute(select(UserQuota).where(UserQuota.user_id == user_id)).scalars().all()
    existing = {r.capability for r in rows}
    changed = False
    for cap, amount in DEFAULT_QUOTAS.items():
        if cap not in existing:
            db.add(UserQuota(user_id=user_id, capability=cap, remaining=amount))
            changed = True
    if changed:
        db.commit()


def grant_quota(db: Session, user_id: int, total: int) -> None:
    """额度包发放：按能力均分，保证每项能力都有可用额度。"""
    caps = list(DEFAULT_QUOTAS)
    if not caps or total <= 0:
        return
    ensure_user_quotas(db, user_id)
    base, rem = divmod(total, len(caps))
    for index, cap in enumerate(caps):
        q = db.execute(
            select(UserQuota).where(
                UserQuota.user_id == user_id, UserQuota.capability == cap
            )
        ).scalar_one_or_none()
        if q:
            q.remaining += base + (1 if index < rem else 0)
    db.flush()


def _ensure_quota(db: Session, user_id: int, capability: str) -> UserQuota:
    q = db.execute(
        select(UserQuota).where(
            UserQuota.user_id == user_id,
            UserQuota.capability == capability,
        )
    ).scalar_one_or_none()
    if q is None:
        q = UserQuota(
            user_id=user_id,
            capability=capability,
            remaining=0,
            reset_at=datetime.now(timezone.utc) + timedelta(days=1),
        )
        db.add(q)
        db.flush()
    return q


def get_quotas(db: Session, user_id: int) -> tuple[str, list[dict]]:
    user = db.get(User, user_id)
    ensure_user_quotas(db, user_id)
    rows = db.execute(select(UserQuota).where(UserQuota.user_id == user_id)).scalars().all()
    return (user.tier if user else "free", [
        {
            "capability": r.capability,
            "remaining": r.remaining,
            "resetAt": r.reset_at,
        }
        for r in rows
    ])


def check_and_reserve(
    db: Session,
    user_id: int,
    capability: str,
    quota_weight: int,
    base_units: int = 1,
) -> int:
    """校验配额并预扣，返回预扣量。并发安全由数据库行锁/事务保证（生产加 SELECT FOR UPDATE）。"""
    q = db.execute(
        select(UserQuota).where(
            UserQuota.user_id == user_id,
            UserQuota.capability == capability,
        )
    ).scalar_one_or_none()
    if q is None and capability in DEFAULT_QUOTAS:
        q = UserQuota(user_id=user_id, capability=capability, remaining=DEFAULT_QUOTAS[capability])
        db.add(q)
        db.flush()
    charge = max(1, base_units) * max(1, quota_weight)
    if q is None or q.remaining < charge:
        raise AppError("QUOTA_EXCEEDED")
    q.remaining -= charge
    db.flush()
    return charge


def check_concurrency(db: Session, user_id: int) -> None:
    """单用户并发任务数 ≤ 3（文档 4.6）。"""
    limit = get_settings().max_concurrent_tasks_per_user
    count = db.execute(
        select(Task).where(
            Task.user_id == user_id,
            Task.status.in_(["queued", "running"]),
        )
    ).scalars().all()
    if len(count) >= limit:
        raise AppError("QUOTA_CONCURRENCY_EXCEEDED")


def settle(
    db: Session,
    task: Task,
    actual_weight: int,
    cost_per_unit: float,
    units: int,
) -> None:
    """成功结算：按实际消耗调整，差额退回。"""
    actual = max(1, units) * max(1, actual_weight)
    diff = task.quota_charged - actual
    if diff > 0:
        q = db.execute(
            select(UserQuota).where(
                UserQuota.user_id == task.user_id,
                UserQuota.capability == task.capability,
            )
        ).scalar_one_or_none()
        if q:
            q.remaining += diff
    task.quota_charged = actual
    db.add(UsageLog(
        user_id=task.user_id,
        task_id=task.id,
        capability=task.capability,
        model_id=task.model_id,
        provider_id=task.provider_id,
        units=units,
        cost=Decimal(str(cost_per_unit * units)),
    ))
    db.flush()


def rollback(db: Session, task: Task) -> None:
    """失败/审核拒绝：回滚预扣配额。"""
    if task.quota_charged <= 0:
        return
    q = db.execute(
        select(UserQuota).where(
            UserQuota.user_id == task.user_id,
            UserQuota.capability == task.capability,
        )
    ).scalar_one_or_none()
    if q is not None:
        q.remaining += task.quota_charged
    task.quota_charged = 0
    db.flush()
