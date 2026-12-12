"""登出令牌黑名单（MVP 单进程内存版）。

JWT 本身无状态，退出登录必须让已签发的 access_token 立即失效。
本模块按 jti 记录撤销状态，过期后自动清理，避免内存持续增长。

生产差异：多副本（ACK / 多 ECS）下进程内状态不共享，应替换为阿里云 Redis/Tair，
以 `jti -> 1` 写入并设置 TTL = token 剩余有效期，get_current_user 处查同一键。
"""
from __future__ import annotations

import threading
import time

_lock = threading.Lock()
# jti -> 过期时间（Unix 秒）
_revoked: dict[str, float] = {}


def _purge_expired(now: float) -> None:
    for jti, exp in list(_revoked.items()):
        if exp <= now:
            _revoked.pop(jti, None)


def revoke(jti: str, exp: float | None = None) -> None:
    """撤销令牌；exp 为该令牌的过期时间，缺省时按 24h 兜底。"""
    if not jti:
        return
    with _lock:
        _purge_expired(time.time())
        _revoked[jti] = exp if exp and exp > time.time() else time.time() + 86400


def is_revoked(jti: str) -> bool:
    if not jti:
        return False
    with _lock:
        exp = _revoked.get(jti)
        if exp is None:
            return False
        if exp <= time.time():
            _revoked.pop(jti, None)
            return False
        return True
