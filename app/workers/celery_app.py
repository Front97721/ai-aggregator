"""Celery 应用配置（对应 3.2 异步 Worker / 4.1 workers）。"""
from __future__ import annotations

from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "ai-aggregator",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.task_worker"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_track_started=True,
    # 本地开发无 Redis 时内联执行任务，避免任务永久 queued。
    task_always_eager=settings.celery_eager,
    task_eager_propagates=False,
)
