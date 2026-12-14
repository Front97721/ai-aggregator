"""硅基流动图像编辑 Provider（图生图 / 扩图 / 抠图）。

统一走 POST /images/generations，通过 `image` 字段传入参考图（base64 data URI 或 URL）。
实测可用模型：Qwen/Qwen-Image-Edit-2509、Qwen/Qwen-Image-Edit（不支持 image_size）。
"""
from __future__ import annotations

import time
from typing import Any

import httpx

from app.config import get_settings
from app.providers.base import Provider, ProviderError, ProviderInput, ProviderOutput
from app.providers.siliconflow_catalog import remote_model_ids

# Qwen-Image-Edit 系列不支持 image_size；其余参数按需透传
_PARAM_WHITELIST = ("num_inference_steps", "guidance_scale", "seed", "negative_prompt", "cfg")


class SiliconFlowImageEditProvider(Provider):
    capability = "image.edit"

    def __init__(
        self,
        provider_id: str,
        model: str,
        cost_per_unit: float = 0.04,
        *,
        timeout_ms: int = 120_000,
    ):
        self.id = provider_id
        self.model = model
        self.cost_per_unit = cost_per_unit
        settings = get_settings()
        self._api_key = settings.siliconflow_api_key.strip()
        self._base_url = settings.siliconflow_base_url.rstrip("/")
        self._timeout = timeout_ms / 1000

    def _safe(self, text: str) -> str:
        s = (text or "")[:400]
        if self._api_key:
            s = s.replace(self._api_key, "***")
        return s

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            return bool(await remote_model_ids(self._api_key, self._base_url, 20))
        except ProviderError:
            return False

    async def execute(self, inp: ProviderInput) -> ProviderOutput:
        started = time.perf_counter()
        if not inp.files:
            raise ProviderError("请先上传参考图片", "INVALID_PARAMS")
        prompt = (inp.prompt or inp.params.get("prompt") or "").strip()
        if not prompt:
            raise ProviderError("请输入编辑指令", "INVALID_PARAMS")

        from app.providers.storage import file_key_to_data_uri

        try:
            image = await file_key_to_data_uri(inp.files[0], timeout=60)
        except (OSError, ValueError, httpx.RequestError) as exc:
            raise ProviderError(f"参考图读取失败：{self._safe(str(exc))}") from exc

        payload: dict[str, Any] = {"model": self.model, "prompt": prompt, "image": image}
        for key in _PARAM_WHITELIST:
            if inp.params.get(key) is not None:
                payload[key] = inp.params[key]

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/images/generations",
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                        "X-Enable-Watermark": "0",
                    },
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise ProviderError(f"模型服务连接失败：{self._safe(str(exc))}") from exc
        if resp.status_code != 200:
            code = "PROVIDER_AUTH_FAILED" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE"
            raise ProviderError(f"模型服务返回 {resp.status_code}：{self._safe(resp.text)}", code)

        try:
            obj = resp.json()
        except ValueError as exc:
            raise ProviderError("模型服务响应格式异常") from exc
        raw = obj.get("images") if isinstance(obj.get("images"), list) else obj.get("data")
        files: list[str] = []
        for item in raw or []:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            b64 = item.get("b64_json")
            if isinstance(url, str) and url:
                files.append(url)
            elif isinstance(b64, str) and b64:
                files.append(f"data:image/png;base64,{b64}")
        if not files:
            raise ProviderError("模型服务未返回图片")

        from app.providers.storage import persist_generated

        files = await persist_generated(files, timeout=self._timeout)
        return ProviderOutput(
            files=files,
            units=len(files),
            latency_ms=(time.perf_counter() - started) * 1000,
        )
