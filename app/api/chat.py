"""流式对话双通道（6.2 / 7.3）：SSE 供 H5，WebSocket 供小程序/App。

两种通道共用同一套鉴权、模型选择、配额与模型调用逻辑，只在传输层分叉。
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.common.deps import CurrentUser, decode_token, get_current_user
from app.common.errors import ERRORS, AppError
from app.database import SessionLocal, get_db
from app.domain.capabilities.registry import assert_supported
from app.domain.moderation.moderation import require_input_passed
from app.domain.router.router import resolve_selection
from app.providers.base import ProviderError, ProviderInput
from app.schemas import ChatRequest

router = APIRouter(prefix="/chat", tags=["对话"])


async def _stream_chat(
    messages: list[dict], model_id: str | None, user: CurrentUser, db: Session
):
    """共用流式生成逻辑：产出增量 token 字符串。"""
    assert_supported("text.chat")
    last = messages[-1]["content"] if messages else ""
    require_input_passed(last)

    # 路由与调用异常一律向上抛出，由传输层转成结构化错误帧；
    # 不再把异常伪装成一段「回答」输出，避免用户误以为已成功生成。
    selection = await resolve_selection("text.chat", user.tier, model_id)
    inp = ProviderInput(messages=messages)
    async for chunk in selection.provider.execute_stream(inp):
        yield chunk


def _error_frame(exc: Exception) -> dict:
    if isinstance(exc, AppError):
        return {"code": exc.code, "message": exc.message}
    if isinstance(exc, ProviderError):
        code = exc.code if exc.code in ERRORS else "PROVIDER_UNAVAILABLE"
        return {"code": code, "message": str(exc) or ERRORS[code].message}
    return {"code": "INTERNAL_ERROR", "message": ERRORS["INTERNAL_ERROR"].message}


@router.post("/completions", summary="流式对话（SSE，H5 端）")
async def chat_completions(
    req: ChatRequest,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    messages = [m.model_dump() for m in req.messages]

    async def event_stream():
        try:
            async for chunk in _stream_chat(messages, req.modelId, user, db):
                # SSE 协议：data: <json>\n\n
                yield f"data: {json.dumps({'delta': chunk}, ensure_ascii=False)}\n\n"
        except Exception as exc:  # noqa: BLE001 - 统一转为结构化错误帧下发
            yield f"data: {json.dumps({'error': _error_frame(exc)}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.websocket("/stream")
async def chat_ws(websocket: WebSocket):
    """WebSocket 通道：握手参数（含 token、modelId）经 query 传入。
    消息格式：入 {"messages":[...], "modelId":"..."}；出 {"delta":"..."} / {"done":true}。
    """
    await websocket.accept()
    token = websocket.query_params.get("token")
    model_id = websocket.query_params.get("modelId") or None
    if not token:
        await websocket.send_json({"error": AppError("AUTH_REQUIRED").message})
        await websocket.close()
        return
    try:
        payload = decode_token(token)
        uid = int(payload["sub"])
        tier = payload.get("tier", "free")
        user = CurrentUser(id=uid, tier=tier)
    except AppError:
        await websocket.send_json({"error": "鉴权失败"})
        await websocket.close()
        return

    db: Session = SessionLocal()
    try:
        while True:
            try:
                data = await websocket.receive_json()
            except WebSocketDisconnect:
                break
            messages = data.get("messages", [])
            mid = data.get("modelId") or model_id
            try:
                async for chunk in _stream_chat(messages, mid, user, db):
                    await websocket.send_json({"delta": chunk})
            except Exception as exc:  # noqa: BLE001 - 结构化错误，不伪装成回答
                err = _error_frame(exc)
                await websocket.send_json({"error": err["message"], "code": err["code"]})
            await websocket.send_json({"done": True})
    finally:
        db.close()
