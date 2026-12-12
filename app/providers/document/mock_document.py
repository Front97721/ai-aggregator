"""文档类 Mock Provider：PDF 问答与 PPT 生成。"""
from __future__ import annotations

from app.providers.base import ProviderInput, ProviderOutput
from app.providers.mock_base import MockProvider


class MockPdfQaProvider(MockProvider):
    def __init__(self, id: str, cost_per_unit: float = 0.01, latency_ms: int = 500, **kw):
        super().__init__(id, "document.parse", cost_per_unit, latency_ms, **kw)

    def _build_output(self, inp: ProviderInput, latency_ms: float) -> ProviderOutput:
        question = inp.params.get("question", "文档的主要问题")
        text = f"（模拟文档问答）针对问题「{question}」：根据文档内容，答案是——第三季度营收同比增长 18%。"
        return ProviderOutput(text=text, units=len(text), latency_ms=latency_ms)


class MockPptProvider(MockProvider):
    def __init__(self, id: str, cost_per_unit: float = 0.02, latency_ms: int = 800, **kw):
        super().__init__(id, "document.parse", cost_per_unit, latency_ms, **kw)

    def _build_output(self, inp: ProviderInput, latency_ms: float) -> ProviderOutput:
        topic = inp.prompt or "演示主题"
        slug = abs(hash(topic)) % 100000
        url = f"https://cdn.example.com/out/mock_ppt_{slug}.pptx"
        return ProviderOutput(files=[url], text=f"已生成「{topic}」的演示文稿", units=1, latency_ms=latency_ms)
