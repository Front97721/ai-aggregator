"""能力注册表与输入→ProviderInput 适配（对应 5.2 命名规范）。

能力标识统一 {类别}.{功能}：text.chat / image.text2img /
document.pdf_qa / audio.asr / document.ppt_gen。
"""
from __future__ import annotations

from app.common.errors import AppError
from app.providers.base import ProviderInput

SUPPORTED_CAPABILITIES: dict[str, str] = {
    "text.chat": "AI 对话",
    "image.text2img": "文生图",
    "document.pdf_qa": "文档问答",
    "audio.asr": "语音转文字",
    "document.ppt_gen": "AI 生成 PPT",
}


def assert_supported(capability: str) -> None:
    if capability not in SUPPORTED_CAPABILITIES:
        raise AppError("CAPABILITY_NOT_FOUND")


def to_provider_input(capability: str, input_data: dict) -> ProviderInput:
    """把 API 的 input 对象适配为统一的 ProviderInput。"""
    prompt = input_data.get("prompt")
    params = dict(input_data.get("params") or {})
    files = list(input_data.get("files") or [])
    messages = list(input_data.get("messages") or [])

    if capability in ("document.pdf_qa",):
        if input_data.get("fileKey"):
            files.append(input_data["fileKey"])
        if input_data.get("question"):
            params["question"] = input_data["question"]
    if capability == "audio.asr" and input_data.get("fileKey"):
        files.append(input_data["fileKey"])
        if input_data.get("language"):
            params["language"] = input_data["language"]
    if capability == "document.ppt_gen" and input_data.get("topic"):
        prompt = prompt or input_data["topic"]

    return ProviderInput(prompt=prompt, messages=messages, files=files, params=params)
