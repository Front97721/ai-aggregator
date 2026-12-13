"""硅基流动线上模型目录拉取与缓存。

用途：/models/remote 供「配置自定义模型」选择线上候选；health_check 复用同一缓存，
避免默认路由对每个候选模型都发一次网络请求。
"""
from __future__ import annotations

import re
import time

import httpx

from app.providers.base import ProviderError

# 官方模型 ID 形如 vendor/model-name，含点、下划线、连字符
_MODEL_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$")

_CACHE_TTL_SECONDS = 300
_cache: dict[str, tuple[float, list[str]]] = {}


def is_valid_model_id(model_id: str) -> bool:
    return bool(_MODEL_ID_PATTERN.match(model_id or ""))


def clear_remote_cache() -> None:
    _cache.clear()


async def remote_model_ids(api_key: str, base_url: str, timeout: float = 30.0) -> list[str]:
    """GET /models 返回线上模型 ID 列表；结果缓存 5 分钟。"""
    key = f"{base_url}|{api_key[-6:]}"
    hit = _cache.get(key)
    if hit and hit[0] > time.monotonic():
        return hit[1]
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(
                f"{base_url.rstrip('/')}/models",
                headers={"Authorization": f"Bearer {api_key}"},
            )
    except httpx.RequestError as exc:
        raise ProviderError("无法连接硅基流动模型服务") from exc
    if resp.status_code in (401, 403):
        raise ProviderError("硅基流动密钥无效或已过期", "PROVIDER_AUTH_FAILED")
    if resp.status_code != 200:
        raise ProviderError(f"获取模型列表失败（{resp.status_code}）")
    try:
        data = resp.json().get("data") or []
        ids = [str(item["id"]) for item in data if isinstance(item, dict) and item.get("id")]
    except (ValueError, TypeError, KeyError) as exc:
        raise ProviderError("模型列表响应格式异常") from exc
    _cache[key] = (time.monotonic() + _CACHE_TTL_SECONDS, ids)
    return ids
