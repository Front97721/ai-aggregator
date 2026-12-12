"""音频类 Mock Provider（语音转文字 ASR）。"""
from __future__ import annotations

from app.providers.base import ProviderInput, ProviderOutput
from app.providers.mock_base import MockProvider


class MockAsrProvider(MockProvider):
    def __init__(self, id: str, cost_per_unit: float = 0.002, latency_ms: int = 400, **kw):
        super().__init__(id, "audio.asr", cost_per_unit, latency_ms, **kw)

    def _build_output(self, inp: ProviderInput, latency_ms: float) -> ProviderOutput:
        file_key = inp.files[0] if inp.files else "unknown.mp3"
        text = f"（模拟转写）文件 {file_key} 的转写结果：这是一段用于演示的语音转文字内容。"
        return ProviderOutput(
            text=text,
            units=max(1, len(text) // 10),
            latency_ms=latency_ms,
        )
