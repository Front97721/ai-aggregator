"""任务状态机（对应技术规格说明书 4.4）。

queued → running → succeeded / rejected
              └→ failed → queued（重试不重复扣配额）
"""
from __future__ import annotations

VALID_TRANSITIONS: dict[str, set[str]] = {
    "queued": {"running"},
    "running": {"succeeded", "failed", "rejected"},
    "failed": {"queued"},   # 手动重试
    "succeeded": set(),
    "rejected": set(),
}

TERMINAL = {"succeeded", "failed", "rejected"}


def can_transition(current: str, target: str) -> bool:
    return target in VALID_TRANSITIONS.get(current, set())


def assert_transition(current: str, target: str) -> None:
    if not can_transition(current, target):
        raise ValueError(f"非法状态迁移：{current} → {target}")
