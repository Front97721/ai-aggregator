"""硅基流动语音合成 Provider（配音，POST /audio/speech）。

实测模型：FunAudioLLM/CosyVoice2-0.5B，返回 audio/mpeg 二进制。
"""
from __future__ import annotations

import time

import httpx

from app.config import get_settings
from app.providers.base import Provider, ProviderError, ProviderInput, ProviderOutput
from app.providers.siliconflow_catalog import remote_model_ids

_DEFAULT_VOICE = "FunAudioLLM/CosyVoice2-0.5B:alex"


class SiliconFlowTTSProvider(Provider):
    capability = "audio.tts"

    def __init__(self, provider_id: str, model: str, cost_per_unit: float = 0.001, timeout_ms: int = 60_000):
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
        text = (inp.prompt or "").strip()
        if not text:
            raise ProviderError("配音文本不能为空", "INVALID_PARAMS")
        voice = str(inp.params.get("voice") or _DEFAULT_VOICE)
        payload = {
            "model": self.model,
            "input": text[:1500],
            "voice": voice,
            "response_format": "mp3",
            "speed": float(inp.params.get("speed") or 1.0),
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/audio/speech",
                    headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
                    json=payload,
                )
        except httpx.RequestError as exc:
            raise ProviderError(f"语音服务连接失败：{self._safe(str(exc))}") from exc
        if resp.status_code != 200 or not resp.content:
            code = "PROVIDER_AUTH_FAILED" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE"
            raise ProviderError(f"语音服务返回 {resp.status_code}：{self._safe(resp.text)}", code)

        from app.providers.storage import persist_bytes

        url = persist_bytes(resp.content, "speech.mp3")
        return ProviderOutput(
            files=[url],
            units=max(1, len(text) // 50),
            latency_ms=(time.perf_counter() - started) * 1000,
        )
