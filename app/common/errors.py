"""统一错误码与异常定义（对应技术规格说明书 6.3 错误码表）。"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorDef:
    code: str
    http_status: int
    message: str


ERRORS: dict[str, ErrorDef] = {
    "AUTH_REQUIRED": ErrorDef("AUTH_REQUIRED", 401, "未登录或登录已过期"),
    "INVALID_CREDENTIALS": ErrorDef("INVALID_CREDENTIALS", 401, "账号或密码错误"),
    "INVALID_PARAMS": ErrorDef("INVALID_PARAMS", 422, "参数格式不正确"),
    "ACCOUNT_EXISTS": ErrorDef("ACCOUNT_EXISTS", 409, "账号已存在，请直接登录"),
    "ACCOUNT_DISABLED": ErrorDef("ACCOUNT_DISABLED", 403, "账号已被禁用"),
    "QUOTA_EXCEEDED": ErrorDef("QUOTA_EXCEEDED", 429, "配额不足"),
    "QUOTA_CONCURRENCY_EXCEEDED": ErrorDef("QUOTA_CONCURRENCY_EXCEEDED", 429, "并发任务数超限"),
    "CONTENT_REJECTED": ErrorDef("CONTENT_REJECTED", 422, "输入内容审核未通过"),
    "CONTENT_OUTPUT_REJECTED": ErrorDef("CONTENT_OUTPUT_REJECTED", 422, "输出内容审核未通过"),
    "CAPABILITY_NOT_FOUND": ErrorDef("CAPABILITY_NOT_FOUND", 404, "能力标识不存在"),
    "MODEL_NOT_FOUND": ErrorDef("MODEL_NOT_FOUND", 404, "模型不存在或已下线"),
    "MODEL_CAPABILITY_MISMATCH": ErrorDef("MODEL_CAPABILITY_MISMATCH", 422, "模型与任务能力不匹配"),
    "MODEL_NOT_ALLOWED": ErrorDef("MODEL_NOT_ALLOWED", 403, "当前档位无权使用该模型"),
    "PROVIDER_UNAVAILABLE": ErrorDef("PROVIDER_UNAVAILABLE", 503, "暂无可用模型服务"),
    "PROVIDER_NOT_CONFIGURED": ErrorDef("PROVIDER_NOT_CONFIGURED", 503, "尚未配置模型服务密钥"),
    "PROVIDER_AUTH_FAILED": ErrorDef("PROVIDER_AUTH_FAILED", 502, "模型服务密钥无效或已过期"),
    "TASK_TIMEOUT": ErrorDef("TASK_TIMEOUT", 504, "任务执行超时"),
    "FILE_TOO_LARGE": ErrorDef("FILE_TOO_LARGE", 413, "上传文件超过限制"),
    "TASK_NOT_FOUND": ErrorDef("TASK_NOT_FOUND", 404, "任务不存在"),
    "INTERNAL_ERROR": ErrorDef("INTERNAL_ERROR", 500, "服务内部错误"),
}


class AppError(Exception):
    """业务异常，由中间件统一映射为 {code, message, traceId}。"""

    def __init__(self, code: str, message: str | None = None, trace_id: str = ""):
        definition = ERRORS.get(code, ERRORS["INTERNAL_ERROR"])
        super().__init__(message or definition.message)
        self.code = code
        self.http_status = definition.http_status
        self.message = message or definition.message
        self.trace_id = trace_id
