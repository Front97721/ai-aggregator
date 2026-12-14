"""AI 助手会话历史：会话与消息持久化（MySQL），支持新建/读取/追加/删除。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, get_current_user
from app.common.errors import AppError
from app.database import get_db
from app.models import ChatConversation, ChatMessage
from app.schemas import (
    AppendMessageRequest, ChatMessageView, ConversationDetail, ConversationView,
    CreateConversationRequest, SuccessResponse,
)

router = APIRouter(prefix="/chat/conversations", tags=["AI 助手会话"])


def _conv_view(c: ChatConversation) -> ConversationView:
    return ConversationView(id=c.id, title=c.title, modelId=c.model_id, updatedAt=c.updated_at)


def _owned(db: Session, conv_id: int, user: CurrentUser) -> ChatConversation:
    row = db.get(ChatConversation, conv_id)
    if not row or row.user_id != user.id:
        raise AppError("INVALID_PARAMS", "会话不存在")
    return row


@router.get("", response_model=list[ConversationView], summary="会话历史列表")
def list_conversations(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(
        select(ChatConversation).where(ChatConversation.user_id == user.id)
        .order_by(ChatConversation.updated_at.desc(), ChatConversation.id.desc())
    ).scalars().all()
    return [_conv_view(c) for c in rows]


@router.post("", response_model=ConversationDetail, summary="新建会话")
def create_conversation(
    req: CreateConversationRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = ChatConversation(user_id=user.id, title=req.title.strip() or "新对话", model_id=req.modelId)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return ConversationDetail(**_conv_view(conv).model_dump(), messages=[])


@router.get("/{conv_id}", response_model=ConversationDetail, summary="会话详情（含消息）")
def get_conversation(
    conv_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _owned(db, conv_id, user)
    rows = db.execute(
        select(ChatMessage).where(ChatMessage.conversation_id == conv.id).order_by(ChatMessage.id.asc())
    ).scalars().all()
    return ConversationDetail(
        **_conv_view(conv).model_dump(),
        messages=[
            ChatMessageView(id=m.id, role=m.role, content=m.content, createdAt=m.created_at)
            for m in rows
        ],
    )


@router.post("/{conv_id}/messages", response_model=ChatMessageView, summary="追加一条消息")
def append_message(
    conv_id: int,
    req: AppendMessageRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _owned(db, conv_id, user)
    row = ChatMessage(
        conversation_id=conv.id, role=req.role,
        content=req.content, provider_id=req.modelId,
    )
    db.add(row)
    if req.modelId:
        conv.model_id = req.modelId
    # 首条用户消息作为会话标题
    if req.role == "user":
        count = db.execute(
            select(func.count()).select_from(ChatMessage).where(
                ChatMessage.conversation_id == conv.id, ChatMessage.role == "user"
            )
        ).scalar() or 0
        if count == 0:
            conv.title = req.content.strip()[:24] or "新对话"
    conv.updated_at = datetime.now()
    db.commit()
    db.refresh(row)
    return ChatMessageView(id=row.id, role=row.role, content=row.content, createdAt=row.created_at)


@router.delete("/{conv_id}", response_model=SuccessResponse, summary="删除会话")
def delete_conversation(
    conv_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _owned(db, conv_id, user)
    msgs = db.execute(
        select(ChatMessage).where(ChatMessage.conversation_id == conv.id)
    ).scalars().all()
    for m in msgs:
        db.delete(m)
    db.delete(conv)
    db.commit()
    return SuccessResponse()
