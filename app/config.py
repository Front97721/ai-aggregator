"""配置加载与校验（Pydantic Settings）。

对应技术规格说明书 4.1 / 12：变更走配置层，不改业务代码。
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """从 .env 与环境变量加载的配置。"""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # 应用
    app_env: Literal["dev", "staging", "prod"] = "dev"
    app_secret_key: str = "change-me-to-a-random-secret"
    log_level: str = "INFO"

    # 数据库与缓存
    database_url: str = "mysql+pymysql://root:root123@localhost:3306/ai_aggregator?charset=utf8mb4"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # JWT
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(default=1440, gt=0)

    # 阿里云 OSS
    oss_access_key_id: str = ""
    oss_access_key_secret: str = ""
    oss_bucket: str = ""
    oss_endpoint: str = "oss-cn-hangzhou.aliyuncs.com"
    oss_cdn_domain: str = ""
    oss_upload_max_bytes: int = Field(default=52_428_800, gt=0)  # 50MB
    # 视频类上传（形象克隆拍摄视频）：MP4/MOV 最大 300MB
    video_upload_max_bytes: int = Field(default=314_572_800, gt=0)

    # 对外可访问的服务基址：用于把生成文件 / 上传文件拼成前端可直接加载的绝对 URL。
    # 本地为 http://localhost:8000；生产改为阿里云 SLB / OSS CDN 域名。
    public_base_url: str = "http://localhost:8000"

    # RAG 与 Provider 模式
    vector_backend: Literal["local", "analyticdb"] = "local"
    # 只保留 live：本项目不提供 Mock / 演示模式，未配置真实凭据时调用会明确失败。
    provider_mode: Literal["live"] = "live"

    # 硅基流动 SiliconFlow（OpenAI 兼容接口）
    # 密钥只从环境变量 / .env 读取，禁止硬编码、禁止入库、禁止写日志。
    siliconflow_api_key: str = ""
    siliconflow_base_url: str = "https://api.siliconflow.cn/v1"
    siliconflow_timeout_ms: int = Field(default=60_000, gt=0)

    # 本地开发：Celery 内联执行（无需 Redis Broker/Worker）。生产保持 False。
    celery_eager: bool = False

    # 任务
    task_max_runtime: int = Field(default=600, gt=0)
    task_poll_interval_ms: int = 2000

    # 单用户并发上限（文档 4.6）
    max_concurrent_tasks_per_user: int = 3

    # 配额系数（文档 4.6：low=1 / medium=3 / high=8）
    cost_tier_weights: dict[str, int] = Field(
        default_factory=lambda: {"low": 1, "medium": 3, "high": 8}
    )

    # 配置与上传路径
    providers_config_path: Path = BASE_DIR / "providers.config.yaml"
    upload_dir: Path = BASE_DIR / "uploads"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def mask_secret(secret: str) -> str:
    """密钥脱敏：仅保留前缀与后 4 位，用于状态接口与日志，绝不输出完整密钥。"""
    s = (secret or "").strip()
    if not s:
        return ""
    prefix = s.split("-", 1)[0] + "-" if "-" in s else ""
    if len(s) <= 8:
        return prefix + "****"
    return f"{prefix}****{s[-4:]}"


def siliconflow_ready() -> bool:
    """是否具备真实调用条件：live 模式且密钥已配置。"""
    s = get_settings()
    return s.provider_mode == "live" and bool(s.siliconflow_api_key.strip())


@lru_cache
def load_providers_config() -> dict[str, Any]:
    """加载模型与路由配置（文档 4.3）。"""
    path = get_settings().providers_config_path
    if not path.exists():
        raise FileNotFoundError(f"供应商配置不存在：{path}")
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    for key in ("models", "routing", "providers"):
        if key not in data:
            raise ValueError(f"供应商配置缺少顶层字段：{key}")
    return data
