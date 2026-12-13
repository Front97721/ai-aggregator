"""内容安全审核（对应技术规格说明书 4.5）。

输入审核在网关层（任务创建前），输出审核在模型返回后、交付前。
本地基线敏感词规则：真实执行拦截，不做假通过；生产需叠加厂商内容安全 API 并留存审核日志。
"""
from __future__ import annotations

from dataclasses import dataclass

from app.common.errors import AppError

# 本地基线敏感词；生产应从配置或审核服务加载，并留存审核日志
_DEMO_BLOCK_WORDS = ["敏感词示例", "违法违规示例"]


@dataclass
class ModerationResult:
    passed: bool
    reason: str = ""


def check_input(text: str | None, files: list[str] | None = None) -> ModerationResult:
    """输入审核：命中返回不通过原因。"""
    if not text:
        return ModerationResult(True)
    for word in _DEMO_BLOCK_WORDS:
        if word in text:
            return ModerationResult(False, f"输入包含违规内容：{word}")
    return ModerationResult(True)


def check_output(text: str | None) -> ModerationResult:
    """输出审核。"""
    if not text:
        return ModerationResult(True)
    for word in _DEMO_BLOCK_WORDS:
        if word in text:
            return ModerationResult(False, f"输出包含违规内容：{word}")
    return ModerationResult(True)


def require_input_passed(text: str | None) -> None:
    result = check_input(text)
    if not result.passed:
        raise AppError("CONTENT_REJECTED", result.reason)


def require_output_passed(text: str | None) -> None:
    result = check_output(text)
    if not result.passed:
        raise AppError("CONTENT_OUTPUT_REJECTED", result.reason)
