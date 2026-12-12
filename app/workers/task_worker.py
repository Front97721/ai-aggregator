"""异步任务执行链路（对应 3.3 异步任务流 / 4.5 输出审核 / 4.3 故障转移）。

链路：queued → running → [路由] → [Provider 执行，含故障转移] →
[输出审核] → [结算/回滚] → succeeded / rejected / failed。
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from app.common.errors import AppError
from app.database import SessionLocal
from app.domain.billing.quota import rollback, settle
from app.domain.capabilities.registry import to_provider_input
from app.domain.moderation.moderation import require_output_passed
from app.domain.router.router import resolve_with_failover
from app.domain.tasks.state_machine import assert_transition
from app.models import Task, User
from app.providers.base import ProviderError, ProviderOutput
from app.workers.celery_app import celery_app


def _set_status(db, task: Task, status: str, error_code: str | None = None):
    assert_transition(task.status, status)
    task.status = status
    task.error_code = error_code
    if status in ("succeeded", "failed", "rejected"):
        task.finished_at = datetime.now(timezone.utc)
    db.commit()


async def _execute(task_id: int) -> None:
    db = SessionLocal()
    try:
        task = db.get(Task, task_id)
        if not task or task.status != "queued":
            return
        user = db.get(User, task.user_id)
        tier = user.tier if user else "free"

        _set_status(db, task, "running")

        inp = to_provider_input(task.capability, task.input or {})

        # 文档问答：注入 RAG 检索上下文
        if task.capability == "document.pdf_qa":
            from app.rag.pipeline import retrieve_context
            file_keys = inp.files or ([inp.params["fileKey"]] if "fileKey" in inp.params else [])
            if file_keys:
                context = retrieve_context(db, file_keys, inp.params.get("question", ""))
                inp.params["context"] = context

        output: ProviderOutput | None = None
        resolved = None
        last_exc: Exception | None = None

        # 故障转移：依次尝试候选（用户指定轨不跨模型，默认轨按顺序降级）
        async for selection in resolve_with_failover(
            task.capability, tier, task.model_id
        ):
            resolved = selection
            task.provider_id = selection.provider.id
            db.commit()
            try:
                output = await selection.provider.execute(inp)
                last_exc = None
                break
            except (ProviderError, Exception) as exc:  # noqa: BLE001 - 统一视为该实例失败
                last_exc = exc
                continue

        if output is None:
            raise last_exc or AppError("PROVIDER_UNAVAILABLE")

        # 输出审核
        if output.text:
            try:
                require_output_passed(output.text)
            except AppError as exc:
                _set_status(db, task, "rejected", exc.code)
                rollback(db, task)
                db.commit()
                return

        # 结算：按实际用量，差额退回
        result = {
            "text": output.text,
            "files": output.files,
        }
        task.output = result
        settle(
            db, task,
            actual_weight=resolved.quota_weight,
            cost_per_unit=resolved.provider.cost_per_unit,
            units=output.units,
        )
        _set_status(db, task, "succeeded")

    except Exception as exc:  # noqa: BLE001 - worker 顶层兜底，保证任务不悬挂
        task = db.get(Task, task_id)
        if task and task.status in ("queued", "running"):
            code = exc.code if isinstance(exc, AppError) else "INTERNAL_ERROR"
            _set_status(db, task, "failed", code)
            rollback(db, task)
            db.commit()
    finally:
        db.close()


@celery_app.task(name="app.workers.task_worker.execute_task", bind=True, max_retries=0)
def execute_task(self, task_id: int) -> None:
    """Celery 入口；内部驱动异步链路。

    eager 模式下本函数被 FastAPI 的 async 端点内联调用，当前线程已有运行中的
    事件循环，直接 asyncio.run 会失败。此时改用独立线程跑新循环；正常 Worker
    进程无运行中循环，走标准 asyncio.run。
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(_execute(task_id))
    else:
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(asyncio.run, _execute(task_id)).result()
