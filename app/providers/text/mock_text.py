"""文本类 Mock Provider。"""
from __future__ import annotations

from app.providers.base import ProviderInput, ProviderOutput
from app.providers.mock_base import MockProvider


class MockTextProvider(MockProvider):
    def __init__(self, id: str, cost_per_unit: float = 0.001, latency_ms: int = 120, **kw):
        super().__init__(id, "text.chat", cost_per_unit, latency_ms, **kw)

    def _build_output(self, inp: ProviderInput, latency_ms: float) -> ProviderOutput:
        last = inp.messages[-1]["content"] if inp.messages else (inp.prompt or "")
        text = f"（模拟文本生成）针对「{last}」：这是由 {self.id} 生成的完整回答。"
        return ProviderOutput(
            text=text,
            input_tokens=len(last) // 2,
            output_tokens=len(text) // 2,
            units=len(text),
            latency_ms=latency_ms,
        )
