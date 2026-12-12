"""认证接口：注册、登录、当前用户、退出登录（供前端获取/销毁 JWT）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header
from passlib.context import CryptContext
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, create_access_token, decode_token, get_current_user
from app.common.errors import AppError
from app.common.token_blacklist import revoke
from app.config import get_settings
from app.database import get_db
from app.models import User, UserQuota
from app.schemas import (
    LoginRequest, RegisterRequest, SuccessResponse, TokenResponse, UserView,
)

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


def _user_view(user: User) -> UserView:
    return UserView(
        userId=user.id, phone=user.phone, email=user.email,
        tier=user.tier, createdAt=user.created_at,
    )


def _token_response(user: User) -> TokenResponse:
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id, user.tier),
        expiresIn=settings.jwt_access_token_expire_minutes * 60,
        user=_user_view(user),
    )


def _authenticate(db: Session, req: LoginRequest) -> User:
    stmt = select(User)
    if req.phone:
        stmt = stmt.where(User.phone == req.phone)
    elif req.email:
        stmt = stmt.where(User.email == req.email)
    else:
        raise AppError("INVALID_PARAMS", "请提供手机号或邮箱")
    user = db.execute(stmt).scalar_one_or_none()
    if not user or not pwd_context.verify(req.password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS")
    if user.status != 1:
        raise AppError("ACCOUNT_DISABLED")
    return user


@router.post("/login", response_model=TokenResponse, summary="登录获取 JWT")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    return _token_response(_authenticate(db, req))


@router.post("/register", response_model=TokenResponse, summary="注册并自动登录")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    if not req.phone and not req.email:
        raise AppError("INVALID_PARAMS", "请提供手机号或邮箱")
    conditions = []
    if req.phone:
        conditions.append(User.phone == req.phone)
    if req.email:
        conditions.append(User.email == req.email)
    exists = db.execute(select(User).where(or_(*conditions))).scalar_one_or_none()
    if exists:
        raise AppError("ACCOUNT_EXISTS")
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
    db.refresh(user)
    return _token_response(user)


@router.get("/me", response_model=UserView, summary="查询当前登录用户")
def me(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(User, user.id)
    if not row:
        raise AppError("AUTH_REQUIRED")
    return _user_view(row)


@router.post("/logout", response_model=SuccessResponse, summary="退出登录（令牌立即失效）")
def logout(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("AUTH_REQUIRED")
    payload = decode_token(authorization.removeprefix("Bearer "))
    revoke(str(payload.get("jti", "")), float(payload.get("exp", 0)))
    return SuccessResponse()
