"""硅基流动声音克隆：POST /uploads/audio/voice。

上传参考音频 + 对应文本，返回可复用的音色标识（speech:name:xxx），
后续 TTS 接口把该标识作为 voice 参数即可用克隆音色合成。
"""
from __future__ import annotations

from pathlib import Path

import httpx

from app.config import get_settings
from app.providers.base import ProviderError

_MODEL = "FunAudioLLM/CosyVoice2-0.5B"


async def clone_voice(
    file_bytes: bytes,
    filename: str,
    ref_text: str,
    custom_name: str,
    timeout: float = 120.0,
) -> str:
    settings = get_settings()
    api_key = settings.siliconflow_api_key.strip()
    if not api_key:
        raise ProviderError("尚未配置硅基流动 API Key", "PROVIDER_NOT_CONFIGURED")
    suffix = Path(filename or "ref.mp3").suffix.lower() or ".mp3"
    mime = {
        ".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
        ".ogg": "audio/ogg", ".webm": "audio/webm",
    }.get(suffix, "audio/mpeg")
    url = settings.siliconflow_base_url.rstrip("/") + "/uploads/audio/voice"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                data={"model": _MODEL, "customName": custom_name[:40], "text": ref_text},
                files={"file": (f"ref{suffix}", file_bytes, mime)},
            )
    except httpx.RequestError as exc:
        raise ProviderError(f"声音克隆服务连接失败：{str(exc)[:300]}") from exc
    if resp.status_code != 200:
        code = "PROVIDER_AUTH_FAILED" if resp.status_code in (401, 403) else "PROVIDER_UNAVAILABLE"
        raise ProviderError(f"声音克隆返回 {resp.status_code}：{resp.text[:400]}", code)
    try:
        uri = str((resp.json() or {}).get("uri") or "")
    except ValueError as exc:
        raise ProviderError("声音克隆响应格式异常") from exc
    if not uri:
        raise ProviderError("声音克隆未返回音色标识")
    return uri
