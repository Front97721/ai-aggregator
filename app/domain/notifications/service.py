"""消息中心服务：由真实业务事件写入站内通知。

通知只由真实业务动作产生（生成任务完成/失败、额度到账等），不写入任何演示数据。
写入方与业务事务共用同一个 Session，业务提交时通知一同落库。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.domain.capabilities.registry import SUPPORTED_CAPABILITIES
from app.models import Notification

CATEGORY_TASK = "task"
CATEGORY_QUOTA = "quota"
CATEGORY_SYSTEM = "system"


def capability_label(capability: str | None) -> str:
    """能力标识 → 中文名称，用于通知标题/正文。"""
    return SUPPORTED_CAPABILITIES.get(capability or "", "AI 创作")


def notify(
    db: Session,
    user_id: int,
    category: str,
    title: str,
    content: str,
    link: str | None = None,
) -> Notification:
    """写入一条未读通知；调用方负责 commit。"""
    row = Notification(
        user_id=user_id,
        category=category,
        title=title,
        content=content,
        link=link,
        is_read=False,
    )
    db.add(row)
    db.flush()
    return row


def notify_task_succeeded(db: Session, task) -> Notification:
    """生成任务完成：写入创作完成通知，并指向素材库。"""
    label = capability_label(task.capability)
    raw_input = task.input or {}
    digest = str(raw_input.get("prompt") or raw_input.get("question") or "").strip()
    digest = digest[:40] + ("…" if len(digest) > 40 else "")
    title = f"{label}已完成"
    content = f"你的{label}任务已生成完成"
    if digest:
        content += f"：{digest}"
    content += "。可前往「素材与作品」查看结果。"
    return notify(db, task.user_id, CATEGORY_TASK, title, content, "/pages/assets/assets")


def notify_task_failed(db: Session, task, error_code: str | None) -> None:
    """生成失败：告知失败原因与额度退回（失败会回滚预扣额度）。"""
    label = capability_label(task.capability)
    reason = {
        "CONTENT_OUTPUT_REJECTED": "生成内容未通过安全审核",
        "CONTENT_REJECTED": "输入内容未通过安全审核",
        "PROVIDER_UNAVAILABLE": "模型服务暂时不可用",
        "PROVIDER_AUTH_FAILED": "模型服务密钥失效",
        "TASK_TIMEOUT": "任务执行超时",
        "CANCELLED": "任务已取消",
    }.get(error_code or "", "模型服务异常")
    notify(
        db,
        task.user_id,
        CATEGORY_TASK,
        f"{label}生成失败",
        f"「{label}」任务未完成：{reason}。本次预扣的 {task.quota_charged} 次额度已退回。",
    )


def notify_quota_granted(db: Session, user_id: int, total: int, order_no: str) -> Notification:
    """额度到账：额度包发放成功。"""
    return notify(
        db,
        user_id,
        CATEGORY_QUOTA,
        "额度到账",
        f"你购买的 {total} 次额度已到账（订单号 {order_no}），已按能力分配到各项功能。",
        "/pages/profile/orders",
    )
