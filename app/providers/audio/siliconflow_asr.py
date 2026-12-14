"""硅基流动语音识别 Provider（自动字幕，POST /audio/transcriptions）。

实测模型：FunAudioLLM/SenseVoiceSmall，multipart 上传音频，返回 {"text": "..."}。
"""
from __future__ import annotations

import time
from pathlib import Path

import httpx

from app.config import get_settings
from app.providers.base import Provider, ProviderError, ProviderInput, ProviderOutput
from app.providers.siliconflow_catalog import remote_model_ids


class SiliconFlowASRProvider(Provider):
    capability = "audio.asr"

    def __init__(self, provider_id: str, model: str, cost_per_unit: float = 0.001, timeout_ms: int = 120_000):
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
            raise ProviderError("请先上传音频文件", "INVALID_PARAMS")

        from app.providers.storage import file_key_bytes

        try:
            raw = await file_key_bytes(inp.files[0], timeout=120)
        except (OSError, ValueError, httpx.RequestError) as exc:
            raise ProviderError(f"音频读取失败：{self._safe(str(exc))}") from exc

        suffix = Path(inp.files[0].split("?")[0]).suffix.lower() or ".mp3"
        mime = {
            ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
            ".mp4": "video/mp4", ".webm": "video/webm", ".ogg": "audio/ogg",
        }.get(suffix, "audio/mpeg")

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    data={"model": self.model},
                    files={"file": (f"audio{suffix}", raw, mime)},
                )
        except httpx.RequestError as exc:
            raise ProviderError(f"语音识别服务连接失败：{self._safe(str(exc))}") from exc
        if resp.status_code != 200:
            code = "PROVIDER_AUTH_FAILED" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE"
            raise ProviderError(f"语音识别返回 {resp.status_code}：{self._safe(resp.text)}", code)
        try:
            obj = resp.json()
        except ValueError as exc:
            raise ProviderError("语音识别响应格式异常") from exc
        text = str(obj.get("text") or "").strip()
        if not text:
            raise ProviderError("未识别到有效语音内容")
        seconds = int((obj.get("usage") or {}).get("seconds") or 0)
        return ProviderOutput(
            text=text,
            units=seconds or max(1, len(text) // 20),
            latency_ms=(time.perf_counter() - started) * 1000,
        )
