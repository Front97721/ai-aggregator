"""硅基流动 SiliconFlow 文本对话 Provider（OpenAI 兼容协议）。

对应技术规格说明书 4.2：业务代码禁止直连供应商 SDK，所有调用经 Provider 抽象。
- 同步执行：POST /chat/completions（stream=false）
- 流式执行：POST /chat/completions（stream=true），逐行解析 SSE
- 健康检查：GET /models（带 TTL 缓存，避免路由时逐模型打网络）

密钥只从 Settings 读取；异常信息统一经 _safe 过滤，杜绝密钥泄漏到日志/前端。
"""
from __future__ import annotations

import json
import time
from typing import Any, AsyncIterator

import httpx

from app.config import get_settings
from app.providers.base import Provider, ProviderError, ProviderInput, ProviderOutput
from app.providers.siliconflow_catalog import remote_model_ids


class SiliconFlowChatProvider(Provider):
    capability = "text.chat"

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
        """错误信息脱敏：绝不带出密钥，且截断上游响应体。"""
        s = (text or "")[:400]
        if self._api_key:
            s = s.replace(self._api_key, "***")
        return s

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def _payload(self, inp: ProviderInput, stream: bool) -> dict[str, Any]:
        messages = inp.messages or (
            [{"role": "user", "content": inp.prompt or ""}] if inp.prompt else []
        )
        if not messages:
            raise ProviderError("对话内容为空", "INVALID_PARAMS")
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
        }
        # 透传可选参数，限定白名单避免注入上游不支持字段
        for key in ("max_tokens", "temperature", "top_p", "frequency_penalty"):
            if key in inp.params and inp.params[key] is not None:
                payload[key] = inp.params[key]
        return payload

    @staticmethod
    def _delta_from_chunk(data: str) -> tuple[str | None, bool]:
        """解析单帧 SSE；返回 (增量文本, 是否结束)。"""
        if data == "[DONE]":
            return None, True
        try:
            obj = json.loads(data)
        except (ValueError, TypeError):
            return None, False
        choices = obj.get("choices") or []
        if not choices:
            return None, False
        choice = choices[0]
        if choice.get("finish_reason"):
            return None, False
        delta = choice.get("delta") or {}
        text = delta.get("content")
        return (text, False) if isinstance(text, str) and text else (None, False)

    # ---------- Provider 接口 ----------
    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            ids = await remote_model_ids(self._api_key, self._base_url, self._timeout)
        except ProviderError:
            return False
        # 目录拉取成功即视为通道健康；自定义模型可能不在目录中，不强制匹配
        return bool(ids)

    async def execute(self, inp: ProviderInput) -> ProviderOutput:
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/chat/completions",
                    headers=self._headers(),
                    json=self._payload(inp, False),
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

    async def execute_stream(self, inp: ProviderInput) -> AsyncIterator[str]:
        payload = self._payload(inp, True)
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                async with client.stream(
                    "POST",
                    f"{self._base_url}/chat/completions",
                    headers=self._headers(),
                    json=payload,
                ) as resp:
                    if resp.status_code != 200:
                        body = await resp.aread()
                        code = "PROVIDER_AUTH_FAILED" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE"
                        raise ProviderError(
                            f"模型服务返回 {resp.status_code}：{self._safe(body.decode(errors='ignore'))}",
                            code,
                        )
                    async for line in resp.aiter_lines():
                        line = line.strip()
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        text, done = self._delta_from_chunk(data)
                        if done:
                            return
                        if text:
                            yield text
        except httpx.RequestError as exc:
            raise ProviderError(f"模型服务连接失败：{self._safe(str(exc))}") from exc
