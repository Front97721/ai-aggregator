"""任务接口：创建任务 / 查询任务 / 取消任务（6.2）。

异步任务流（3.3）：网关注入 user_id → 校验模型权限/配额 → 输入审核 →
预扣配额 → 写 tasks 表(queued) → 投递 Celery → worker 执行。
"""
from __future__ import annotations

import asyncio
import threading

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import AppError
from app.database import get_db
from app.domain.billing.quota import check_and_reserve, check_concurrency
from app.domain.capabilities.registry import assert_supported
from app.domain.moderation.moderation import require_input_passed
from app.domain.router.router import resolve_selection
from app.models import Task
from app.schemas import CreateTaskRequest, CreateTaskResponse, TaskView
from app.workers.task_worker import _execute as run_task_async
from app.workers.task_worker import execute_task

router = APIRouter(prefix="/tasks", tags=["任务"])


def _dispatch(task_id: int, capability: str) -> None:
    """视频类任务耗时长（分钟级），放到后台线程执行，避免阻塞创建请求。"""
    if capability.startswith("video."):
        threading.Thread(target=lambda: asyncio.run(run_task_async(task_id)), daemon=True).start()
        return
    execute_task.delay(task_id)


def _to_view(task: Task) -> TaskView:
    return TaskView(
        taskId=str(task.id),
        status=task.status,
        capability=task.capability,
        modelId=task.model_id,
        providerId=task.provider_id,
        output=task.output,
        errorCode=task.error_code,
        createdAt=task.created_at,
        finishedAt=task.finished_at,
    )


@router.post("", response_model=CreateTaskResponse, status_code=202, summary="创建任务")
async def create_task(
    req: CreateTaskRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_supported(req.capability)

    # 输入审核（网关层）
    text = req.input.prompt or req.input.params.get("question") or ""
    require_input_passed(text)

    # 模型选择（用户指定 / 默认路由双轨）
    selection = await resolve_selection(req.capability, user.tier, req.modelId)

    # 并发与配额校验、预扣（文生图一次可生成多张，按张数扣减额度）
    check_concurrency(db, user.id)
    input_payload = req.input.model_dump(by_alias=True)
    # 幂等保护：3 秒内相同请求视为重复点击，直接返回已创建任务，避免重复扣额度
    from datetime import datetime, timedelta

    duplicate = db.execute(
        select(Task).where(
            Task.user_id == user.id,
            Task.capability == req.capability,
            Task.created_at >= datetime.now() - timedelta(seconds=3),
        ).order_by(Task.id.desc())
    ).scalars().first()
    if duplicate and duplicate.input == input_payload and duplicate.status in ("queued", "running"):
        return CreateTaskResponse(
            taskId=str(duplicate.id),
            status=duplicate.status,
            modelId=duplicate.model_id,
            quotaCharged=duplicate.quota_charged,
        )
    unit_count = 1
    if req.capability == "image.text2img":
        try:
            unit_count = max(1, min(4, int(req.input.params.get("count") or 1)))
        except (TypeError, ValueError):
            unit_count = 1
    charge = check_and_reserve(db, user.id, req.capability, selection.quota_weight, base_units=unit_count)

    task = Task(
        user_id=user.id,
        capability=req.capability,
        model_id=selection.model.id,
        provider_id=selection.provider.id,
        status="queued",
        input=req.input.model_dump(by_alias=True),
        quota_charged=charge,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # 投递异步任务
    _dispatch(task.id, req.capability)
    return CreateTaskResponse(
        taskId=str(task.id),
        status="queued",
        modelId=selection.model.id,
        quotaCharged=charge,
    )


@router.get("/{task_id}", response_model=TaskView, summary="查询任务")
def get_task(
    task_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        tid = int(task_id)
    except ValueError:
        raise AppError("TASK_NOT_FOUND")
    task = db.get(Task, tid)
    if not task or task.user_id != user.id:
        raise AppError("TASK_NOT_FOUND")
    return _to_view(task)


@router.post("/{task_id}/retry", response_model=CreateTaskResponse, summary="重试失败任务")
def retry_task(
    task_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """失败重试不重复扣配额（4.4）。"""
    try:
        tid = int(task_id)
    except ValueError:
        raise AppError("TASK_NOT_FOUND")
    task = db.get(Task, tid)
    if not task or task.user_id != user.id or task.status != "failed":
        raise AppError("TASK_NOT_FOUND", "任务不存在或不可重试")
    task.status = "queued"
    task.error_code = None
    db.commit()
    _dispatch(task.id, task.capability)
    return CreateTaskResponse(taskId=str(task.id), status="queued", modelId=task.model_id)


@router.delete("/{task_id}", response_model=CreateTaskResponse, summary="取消任务")
def cancel_task(
    task_id: str,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """仅 queued 状态可取消（4.4）。"""
    try:
        tid = int(task_id)
    except ValueError:
        raise AppError("TASK_NOT_FOUND")
    task = db.get(Task, tid)
    if not task or task.user_id != user.id:
        raise AppError("TASK_NOT_FOUND")
    if task.status != "queued":
        raise AppError("TASK_NOT_FOUND", "仅排队中的任务可取消")
    task.status = "failed"
    task.error_code = "CANCELLED"
    db.commit()
    from app.domain.billing.quota import rollback
    from app.domain.notifications.service import notify_task_failed
    notify_task_failed(db, task, "CANCELLED")
    rollback(db, task)
    db.commit()
    return CreateTaskResponse(taskId=str(task.id), status=task.status, modelId=task.model_id)
