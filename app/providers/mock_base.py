"""Mock Provider 公共基类（默认 provider_mode=mock 时使用）。

用途：在没有真实供应商密钥时，让 5 项 MVP 能力端到端跑通。
生产环境在 providers.config.yaml 把 provider 换成真实实现即可。
"""
from __future__ import annotations

import asyncio
import time
from typing import AsyncIterator

from app.providers.base import Provider, ProviderInput, ProviderOutput


class MockProvider(Provider):
    """可配置延迟与失败率的 Mock Provider，模拟真实模型行为。"""

    def __init__(
        self,
        id: str,
        capability: str,
        cost_per_unit: float = 0.001,
        latency_ms: int = 150,
        fail_rate: float = 0.0,
    ) -> None:
        self.id = id
        self.capability = capability  # type: ignore[assignment]
        self.cost_per_unit = cost_per_unit
        self.latency_ms = latency_ms
        self.fail_rate = fail_rate
        self._fail_count = 0

    async def health_check(self) -> bool:
        return True

    async def _maybe_fail(self) -> None:
        if self.fail_rate > 0:
            import random
            if random.random() < self.fail_rate:
                self._fail_count += 1
                from app.providers.base import ProviderError
                raise ProviderError(f"Mock provider {self.id} 模拟调用失败")

    async def execute(self, inp: ProviderInput) -> ProviderOutput:
        start = time.perf_counter()
        await asyncio.sleep(self.latency_ms / 1000)
        await self._maybe_fail()
        return self._build_output(inp, (time.perf_counter() - start) * 1000)

    def _build_output(self, inp: ProviderInput, latency_ms: float) -> ProviderOutput:
        return ProviderOutput(latency_ms=latency_ms)

    async def execute_stream(self, inp: ProviderInput) -> AsyncIterator[str]:
        start = time.perf_counter()
        await self._maybe_fail()
        text = self._stream_text(inp)
        for ch in text:
            await asyncio.sleep(0.03)
            yield ch
        yield f"[latency={int((time.perf_counter() - start) * 1000)}ms]"

    def _stream_text(self, inp: ProviderInput) -> str:
        last = inp.messages[-1]["content"] if inp.messages else (inp.prompt or "")
        return f"（模拟流式输出）关于「{last}」，这是来自 {self.id} 的回答：秋天是收获的季节，风掠过金黄的田野。"
