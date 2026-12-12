"""FastAPI 应用入口（对应 4.1 main.py）。"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.common.middleware import install_exception_handlers
from app.config import get_settings
from app.database import engine
from app.models import Base

settings = get_settings()

app = FastAPI(
    title="AI 能力聚合 APP API",
    version="1.0.0",
    description="聚合多类 AI 大模型能力的统一网关（MVP）",
)

install_exception_handlers(app)

# 本地前端（H5 5173 / 小程序 / App）跨源调用；生产改为配置白名单域名。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

# 本地上传文件的静态访问（生产走 OSS CDN）
settings.upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(settings.upload_dir)), name="static")


@app.on_event("startup")
def on_startup() -> None:
    """建表（MVP 便利；生产用 Alembic 迁移）。"""
    if settings.app_env == "dev":
        Base.metadata.create_all(bind=engine)


@app.get("/health", tags=["运维"])
def health():
    return {"status": "ok", "env": settings.app_env}
