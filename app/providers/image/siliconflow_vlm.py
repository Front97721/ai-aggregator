"""硅基流动视觉语言模型（VLM）Provider：图片理解 / 拍照识别计数。

走 OpenAI 兼容的 POST /chat/completions，把上传图片以 data URI 形式
注入 user message 的多模态 content（type=image_url），让视觉模型
（Qwen3-VL 等）直接读图输出文本结果。

与 SiliconFlowChatProvider 的区别：
- 必须带图片（inp.files 非空），否则明确报错；
- 把 fileKey 转成 base64 data URI（本地 /static 地址上游服务器访问不到，
  必须内联传图），再拼装成多模态 messages。
"""
from __future__ import annotations

import time
from typing import Any

import httpx

from app.config import get_settings
from app.providers.base import Provider, ProviderError, ProviderInput, ProviderOutput
from app.providers.siliconflow_catalog import remote_model_ids


class SiliconFlowVLMProvider(Provider):
    capability = "image.skewer"

    def __init__(
        self,
        provider_id: str,
        model: str,
        cost_per_unit: float = 0.001,
        *,
        api_key: str = "",
        base_url: str = "",
        timeout_ms: int = 60_000,
    ):
        self.id = provider_id
        self.model = model
        self.cost_per_unit = cost_per_unit
        settings = get_settings()
        self._api_key = (api_key or settings.siliconflow_api_key).strip()
        self._base_url = (base_url or settings.siliconflow_base_url).rstrip("/")
        self._timeout = timeout_ms / 1000

    # ---------- 内部工具 ----------
    def _safe(self, text: str) -> str:
        s = (text or "")[:400]
        if self._api_key:
            s = s.replace(self._api_key, "***")
        return s

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    async def _build_messages(self, inp: ProviderInput) -> list[dict[str, Any]]:
        """把 system / user 文本与上传图片拼装成多模态 messages。"""
        if not inp.files:
            raise ProviderError("请先上传图片", "INVALID_PARAMS")

        system_text: str | None = None
        user_text = ""
        for msg in inp.messages:
            role = msg.get("role")
            content = msg.get("content")
            if role == "system" and isinstance(content, str):
                system_text = content
            elif role == "user" and isinstance(content, str) and content:
                user_text = content
        if not user_text:
            user_text = (inp.prompt or "").strip() or "请识别这张图片的内容"

        from app.providers.storage import file_key_to_data_uri

        content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]
        for file_key in inp.files:
            try:
                data_uri = await file_key_to_data_uri(file_key, timeout=self._timeout)
            except (OSError, ValueError, httpx.RequestError) as exc:
                raise ProviderError(f"图片读取失败：{self._safe(str(exc))}") from exc
            content.append({"type": "image_url", "image_url": {"url": data_uri}})

        messages: list[dict[str, Any]] = []
        if system_text:
            messages.append({"role": "system", "content": system_text})
        messages.append({"role": "user", "content": content})
        return messages

    # ---------- Provider 接口 ----------
    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            return bool(await remote_model_ids(self._api_key, self._base_url, 20))
        except ProviderError:
            return False

    async def execute(self, inp: ProviderInput) -> ProviderOutput:
        started = time.perf_counter()
        messages = await self._build_messages(inp)
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }
        for key in ("max_tokens", "temperature", "top_p"):
            if inp.params.get(key) is not None:
                payload[key] = inp.params[key]

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise ProviderError(f"模型服务连接失败：{self._safe(str(exc))}") from exc
        if resp.status_code != 200:
            code = "PROVIDER_AUTH_FAILED" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE"
            raise ProviderError(f"模型服务返回 {resp.status_code}：{self._safe(resp.text)}", code)
        try:
            obj = resp.json()
            text = obj["choices"][0]["message"]["content"]
            usage = obj.get("usage") or {}
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError("模型服务响应格式异常") from exc
        return ProviderOutput(
            text=text or "",
            input_tokens=int(usage.get("prompt_tokens") or 0),
            output_tokens=int(usage.get("completion_tokens") or 0),
            units=len(text or ""),
            latency_ms=(time.perf_counter() - started) * 1000,
        )
