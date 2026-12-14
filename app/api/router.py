"""API 路由聚合：统一挂载 /api/v1 下的所有接口。"""
from __future__ import annotations

from fastapi import APIRouter

from app.api import (
    account, assets, auth, chat, chat_history, digital, files, models, notifications,
    quota, tasks,
)

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(models.router)
api_router.include_router(tasks.router)
api_router.include_router(chat.router)
api_router.include_router(chat_history.router)
api_router.include_router(files.router)
api_router.include_router(quota.router)
api_router.include_router(notifications.router)
api_router.include_router(account.router)
api_router.include_router(assets.router)
api_router.include_router(digital.router)
