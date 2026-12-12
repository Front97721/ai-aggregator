"""依赖注入：鉴权、当前用户（对应 4.1 deps.py）。"""
from __future__ import annotations

from dataclasses import dataclass

import jwt
from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.common.errors import AppError
from app.config import get_settings
from app.database import get_db
from app.models import User


@dataclass
class CurrentUser:
    id: int
    tier: str


def decode_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(
            token, settings.app_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except jwt.PyJWTError:
        raise AppError("AUTH_REQUIRED")


def create_access_token(user_id: int, tier: str) -> str:
    settings = get_settings()
    from datetime import datetime, timedelta, timezone
    payload = {
        "sub": str(user_id),
        "tier": tier,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.app_secret_key, algorithm=settings.jwt_algorithm)


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("AUTH_REQUIRED")
    payload = decode_token(authorization.removeprefix("Bearer "))
    try:
        uid = int(payload["sub"])
    except (KeyError, ValueError):
        raise AppError("AUTH_REQUIRED")
    user = db.get(User, uid)
    if not user or user.status != 1:
        raise AppError("AUTH_REQUIRED")
    return CurrentUser(id=uid, tier=user.tier)
