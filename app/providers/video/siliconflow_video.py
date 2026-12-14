"""硅基流动视频生成 Provider（文生视频 / 图生视频）。

接口：POST /video/submit 创建任务 → 轮询 POST /video/status 获取结果。
实测模型：MiniMaxAI/MiniMax-H3，支持 prompt 与 images[first_frame] 首帧生视频。
"""
from __future__ import annotations

import asyncio
import time

import httpx

from app.config import get_settings
from app.providers.base import Provider, ProviderError, ProviderInput, ProviderOutput
from app.providers.siliconflow_catalog import remote_model_ids

_POLL_INTERVAL = 5
_MAX_WAIT = 560


class SiliconFlowVideoProvider(Provider):
    capability = "video.generate"

    def __init__(self, provider_id: str, model: str, cost_per_unit: float = 0.5, timeout_ms: int = 600_000):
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

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}

    async def execute(self, inp: ProviderInput) -> ProviderOutput:
        started = time.perf_counter()
        prompt = (inp.prompt or "").strip()
        if not prompt:
            raise ProviderError("请输入视频描述", "INVALID_PARAMS")

        payload: dict = {
            "model": self.model,
            "prompt": prompt[:800],
            "duration": int(inp.params.get("duration") or 5),
            "resolution": str(inp.params.get("resolution") or "768p"),
            "ratio": str(inp.params.get("ratio") or "16:9"),
        }
        if inp.files:
            from app.providers.storage import file_key_to_data_uri

            try:
                uri = await file_key_to_data_uri(inp.files[0], timeout=120)
            except (OSError, ValueError, httpx.RequestError) as exc:
                raise ProviderError(f"首帧图片读取失败：{self._safe(str(exc))}") from exc
            payload["images"] = [{"url": uri, "role": "first_frame"}]

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                resp = await client.post(
                    f"{self._base_url}/video/submit", headers=self._headers(), json=payload
                )
            except httpx.RequestError as exc:
                raise ProviderError(f"视频服务连接失败：{self._safe(str(exc))}") from exc
            if resp.status_code != 200:
                code = "PROVIDER_AUTH_FAILED" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE"
                raise ProviderError(f"视频服务返回 {resp.status_code}：{self._safe(resp.text)}", code)
            request_id = str((resp.json() or {}).get("requestId") or "")
            if not request_id:
                raise ProviderError("视频服务未返回任务 ID")

            deadline = time.monotonic() + min(_MAX_WAIT, self._timeout)
            video_url = ""
            while time.monotonic() < deadline:
                await asyncio.sleep(_POLL_INTERVAL)
                try:
                    st = await client.post(
                        f"{self._base_url}/video/status",
                        headers=self._headers(),
                        json={"requestId": request_id},
                    )
                except httpx.RequestError:
                    continue
                if st.status_code != 200:
                    continue
                body = st.json() or {}
                status = str(body.get("status") or "")
                if status == "Succeed":
                    videos = ((body.get("results") or {}).get("videos") or [])
                    if videos and isinstance(videos[0], dict):
                        video_url = str(videos[0].get("url") or "")
                    break
                if status == "Failed":
                    raise ProviderError(f"视频生成失败：{self._safe(str(body.get('reason') or ''))}")
            if not video_url:
                raise ProviderError("视频生成超时，请稍后重试", "TASK_TIMEOUT")

        from app.providers.storage import persist_generated

        files = await persist_generated([video_url], timeout=180)
        return ProviderOutput(
            files=files,
            units=1,
            latency_ms=(time.perf_counter() - started) * 1000,
        )
