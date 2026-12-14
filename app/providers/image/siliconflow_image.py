"""硅基流动 SiliconFlow 文生图 Provider（POST /images/generations）。

对应技术规格说明书 4.2：业务代码禁止直连供应商 SDK，所有调用经 Provider 抽象。
- 同步执行：POST /images/generations，兼容上游 `data` / `images` 两种响应结构，
  支持 `url` 与 `b64_json`（后者转成 data URI，前端可直接渲染）
- 健康检查：复用 GET /models 的 TTL 缓存
- 图片类 Provider 不支持流式输出，沿用基类 NotImplementedError

密钥只从 Settings 读取；异常信息统一经 _safe 过滤，杜绝密钥泄漏到日志/前端。
"""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from app.config import get_settings
from app.providers.base import Provider, ProviderError, ProviderInput, ProviderOutput
from app.providers.siliconflow_catalog import remote_model_ids

# 允许透传的生成参数白名单，避免把业务字段注入上游
_PARAM_WHITELIST = (
    "image_size", "batch_size", "num_inference_steps", "guidance_scale",
    "negative_prompt", "seed", "response_format", "cfg", "steps",
)


class SiliconFlowImageProvider(Provider):
    capability = "image.generate"

    def __init__(
        self,
        provider_id: str,
        model: str,
        cost_per_unit: float = 0.02,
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

    def _payload(self, inp: ProviderInput) -> dict[str, Any]:
        prompt = (
            inp.prompt
            or inp.params.get("prompt")
            or (inp.messages[-1]["content"] if inp.messages else "")
        )
        if not isinstance(prompt, str) or not prompt.strip():
            raise ProviderError("图像描述不能为空", "INVALID_PARAMS")
        payload: dict[str, Any] = {"model": self.model, "prompt": prompt.strip()}
        for key in _PARAM_WHITELIST:
            if key in inp.params and inp.params[key] is not None:
                payload[key] = inp.params[key]
        return payload

    @staticmethod
    def _extract_files(obj: dict[str, Any]) -> list[str]:
        """兼容 OpenAI 风格 data[] 与硅基流动 images[] 两种响应。"""
        raw = obj.get("data")
        if not isinstance(raw, list):
            raw = obj.get("images")
        if not isinstance(raw, list):
            return []
        files: list[str] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if isinstance(url, str) and url:
                files.append(url)
                continue
            b64 = item.get("b64_json")
            if isinstance(b64, str) and b64:
                mime = item.get("content_type") or "image/png"
                files.append(f"data:{mime};base64,{b64}")
        return files

    # ---------- Provider 接口 ----------
    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            ids = await remote_model_ids(self._api_key, self._base_url, self._timeout)
        except ProviderError:
            return False
        return bool(ids)

    async def execute(self, inp: ProviderInput) -> ProviderOutput:
        started = time.perf_counter()
        try:
            count = max(1, min(4, int(inp.params.get("count") or 1)))
        except (TypeError, ValueError):
            count = 1
        try:
            base_payload = self._payload(inp)
        except ProviderError:
            raise
        # count 是业务扩展字段，不传给上游；上游按张计费，这里并发发起多次真实请求
        base_payload.pop("batch_size", None)

        async def generate_one(index: int) -> list[str]:
            payload = dict(base_payload)
            if "seed" in payload and payload["seed"] is not None:
                payload["seed"] = int(payload["seed"]) + index
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(
                        f"{self._base_url}/images/generations",
                        headers=self._headers(),
                        json=payload,
                    )
            except httpx.RequestError as exc:
                raise ProviderError(f"模型服务连接失败：{self._safe(str(exc))}") from exc
            if resp.status_code != 200:
                code = "PROVIDER_AUTH_FAILED" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE"
                raise ProviderError(f"模型服务返回 {resp.status_code}：{self._safe(resp.text)}", code)
            try:
                return self._extract_files(resp.json())
            except (ValueError, TypeError) as exc:
                raise ProviderError("模型服务响应格式异常") from exc

        results = await asyncio.gather(
            *(generate_one(i) for i in range(count)), return_exceptions=True
        )
        files: list[str] = []
        errors: list[Exception] = []
        for item in results:
            if isinstance(item, Exception):
                errors.append(item)
            else:
                files.extend(item)
        if not files:
            raise errors[0] if errors else ProviderError("模型服务未返回图片")
        # 上游 URL 为带有效期的临时链接，落盘后返回稳定的持久地址
        from app.providers.storage import persist_generated

        files = await persist_generated(files, timeout=self._timeout)
        return ProviderOutput(
            files=files,
            units=len(files),
            latency_ms=(time.perf_counter() - started) * 1000,
        )
