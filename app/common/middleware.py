"""异常映射中间件：AppError → {code, message, traceId}（对应 6.1 错误格式）。"""
from __future__ import annotations

import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.common.errors import AppError, ERRORS


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        trace_id = exc.trace_id or uuid.uuid4().hex
        return JSONResponse(
            status_code=exc.http_status,
            content={"code": exc.code, "message": exc.message, "traceId": trace_id},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception):
        trace_id = uuid.uuid4().hex
        definition = ERRORS["INTERNAL_ERROR"]
        return JSONResponse(
            status_code=500,
            content={"code": definition.code, "message": definition.message, "traceId": trace_id},
        )
