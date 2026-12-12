"""认证接口：注册与登录（供前端获取 JWT）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.common.deps import create_access_token
from app.common.errors import AppError
from app.database import get_db
from app.models import User, UserQuota
from app.schemas import LoginRequest, RegisterRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["认证"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# MVP 五项能力的初始配额
_DEFAULT_QUOTAS = {
    "text.chat": 1000,
    "image.text2img": 100,
    "document.pdf_qa": 100,
    "audio.asr": 100,
    "document.ppt_gen": 50,
}


def _authenticate(db: Session, req: LoginRequest) -> User:
    stmt = select(User)
    if req.phone:
        stmt = stmt.where(User.phone == req.phone)
    elif req.email:
        stmt = stmt.where(User.email == req.email)
    else:
        raise AppError("INVALID_CREDENTIALS")
    user = db.execute(stmt).scalar_one_or_none()
    if not user or not pwd_context.verify(req.password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS")
    if user.status != 1:
        raise AppError("INVALID_CREDENTIALS", "账号已禁用")
    return user


@router.post("/login", response_model=TokenResponse, summary="登录获取 JWT")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = _authenticate(db, req)
    return TokenResponse(access_token=create_access_token(user.id, user.tier))


@router.post("/register", response_model=TokenResponse, summary="注册（MVP 简化）")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    if not req.phone and not req.email:
        raise AppError("INVALID_CREDENTIALS", "需提供手机号或邮箱")
    exists = db.execute(
        select(User).where(
            (User.phone == req.phone) if req.phone else (User.email == req.email)
        )
    ).scalar_one_or_none()
    if exists:
        raise AppError("INVALID_CREDENTIALS", "账号已存在")
    user = User(
        phone=req.phone,
        email=req.email,
        password_hash=pwd_context.hash(req.password),
        tier="free",
        status=1,
    )
    db.add(user)
    db.flush()
    for cap, amount in _DEFAULT_QUOTAS.items():
        db.add(UserQuota(user_id=user.id, capability=cap, remaining=amount))
    db.commit()
    return TokenResponse(access_token=create_access_token(user.id, user.tier))
