"""异常映射中间件：AppError → {code, message, traceId}（对应 6.1 错误格式）。"""
from __future__ import annotations

import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.common.errors import AppError, ERRORS
from app.providers.base import ProviderError


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        """Pydantic 参数校验失败统一映射为业务错误码，前端不解析 FastAPI detail 结构。"""
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(x) for x in first.get("loc", [])[1:]) or "参数"
        msg = str(first.get("msg", "参数格式不正确"))
        return JSONResponse(
            status_code=422,
            content={
                "code": "INVALID_PARAMS",
                "message": f"{loc}：{msg}" if loc else msg,
                "traceId": uuid.uuid4().hex,
            },
        )

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        trace_id = exc.trace_id or uuid.uuid4().hex
        return JSONResponse(
            status_code=exc.http_status,
            content={"code": exc.code, "message": exc.message, "traceId": trace_id},
        )

    @app.exception_handler(ProviderError)
    async def provider_error_handler(request: Request, exc: ProviderError):
        """供应商层异常按错误码映射到业务响应，避免「未配置密钥」被吞成 500。"""
        definition = ERRORS.get(exc.code, ERRORS["PROVIDER_UNAVAILABLE"])
        return JSONResponse(
            status_code=definition.http_status,
            content={
                "code": definition.code,
                "message": str(exc) or definition.message,
                "traceId": uuid.uuid4().hex,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception):
        trace_id = uuid.uuid4().hex
        definition = ERRORS["INTERNAL_ERROR"]
        return JSONResponse(
            status_code=500,
            content={"code": definition.code, "message": definition.message, "traceId": trace_id},
        )
