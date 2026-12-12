"""图像类 Mock Provider。"""
from __future__ import annotations

from app.providers.base import ProviderInput, ProviderOutput
from app.providers.mock_base import MockProvider


class MockImageProvider(MockProvider):
    def __init__(self, id: str, cost_per_unit: float = 0.02, latency_ms: int = 600, **kw):
        super().__init__(id, "image.generate", cost_per_unit, latency_ms, **kw)

    def _build_output(self, inp: ProviderInput, latency_ms: float) -> ProviderOutput:
        # 真实实现中此处调用对象存储上传并返回 CDN URL
        slug = abs(hash(inp.prompt or "")) % 100000
        url = f"https://cdn.example.com/out/mock_{self.id}_{slug}.png"
        return ProviderOutput(files=[url], units=1, latency_ms=latency_ms)
