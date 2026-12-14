"""同步硅基流动线上模型目录与 providers.config.yaml 的 models.text.chat 清单。

对比线上 GET /models 与配置清单，输出「新增项」（线上有、配置无）与
「失效项」（配置有、线上无）；只有用户确认后才写回配置，未确认不改文件。

用法：
    python -m app.cli.sync_models                  # 对比 → 交互确认 → 写回
    python -m app.cli.sync_models --dry-run        # 只对比，不询问也不写文件
    python -m app.cli.sync_models --yes            # 跳过确认直接写回（自动化用）
    python -m app.cli.sync_models --all            # 不过滤对话模型，列出线上全部新增
    python -m app.cli.sync_models --config <path>  # 比对指定配置文件

写回规则（保持注释、顺序与手写格式，不重排已有条目）：
- 新增项：在 models.text.chat 末尾追加条目，并在 providers 段追加对应的 type: siliconflow 配置
- 失效项：只把该条目 status 改成 offline（文件头约定「变更模型上下线只改 status」），不删除
"""
from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from app.config import get_settings
from app.providers.base import ProviderError
from app.providers.siliconflow_catalog import is_valid_model_id, remote_model_ids

CAPABILITY = "text.chat"

_SECTION_KEY = re.compile(r"^  text\.chat:\s*$")
_ENTRY_ID = re.compile(r"^    - id:\s*(\S.*?)\s*$")
_ENTRY_STATUS = re.compile(r"^      status:.*$")
# 线上 /models 只返回 id、不返回模型类型：按命名特征排除明显不是对话模型的条目，
# 避免把向量 / 重排 / 语音 / 图像模型当成「新增对话模型」；--all 可关闭该过滤。
_NON_CHAT_HINTS = (
    "embedding", "reranker", "bge", "ocr", "image", "kolors",
    "asr", "gsr", "audio", "cosyvoice", "sensevoice", "ttsd", "captioner",
)
# Pro/、LoRA/ 是同一模型的付费 / 专属副本，默认不纳入对话清单
_SKIP_PREFIXES = ("pro/", "lora/")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli.sync_models",
        description="比对硅基流动线上模型目录与 providers.config.yaml 的 models.text.chat，确认后写回。",
    )
    parser.add_argument("--dry-run", action="store_true", help="只输出差异，不询问也不写文件")
    parser.add_argument("-y", "--yes", action="store_true", help="跳过交互确认直接写回（自动化用）")
    parser.add_argument("--all", action="store_true", help="不按命名过滤对话模型，列出线上全部新增项")
    parser.add_argument("--config", type=Path, default=None, help="配置文件路径，默认取 settings.providers_config_path")
    parser.add_argument("--timeout", type=float, default=None, help="请求线上目录的超时（秒），默认取 SILICONFLOW_TIMEOUT_MS")
    return parser.parse_args(argv)


def _is_chat_candidate(model_id: str) -> bool:
    low = model_id.lower()
    if low.startswith(_SKIP_PREFIXES):
        return False
    return not any(hint in low for hint in _NON_CHAT_HINTS)


def _load_config(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    entries = (data.get("models") or {}).get(CAPABILITY) or []
    return data, [e for e in entries if isinstance(e, dict) and e.get("id")]


def _read_lines(path: Path) -> tuple[list[str], str]:
    """按原样读取行（保留 CRLF / LF），返回行列表与文件使用的换行符。"""
    with path.open("r", encoding="utf-8", newline="") as fh:
        lines = fh.readlines()
    eol = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    return lines, eol


def _section_bounds(lines: list[str]) -> tuple[int, int]:
    """返回 models.text.chat 区块的 [键行下标, 区块结束下标)。"""
    start = next((i for i, line in enumerate(lines) if _SECTION_KEY.match(line)), None)
    if start is None:
        raise ValueError(f"配置中找不到 models.{CAPABILITY} 区块")
    end = start + 1
    while end < len(lines):
        line = lines[end]
        stripped = line.strip()
        if stripped and not line.startswith("    ") and not stripped.startswith("#"):
            break
        end += 1
    return start, end


def _entry_spans(lines: list[str], start: int, end: int) -> dict[str, tuple[int, int]]:
    """返回 model_id → 条目行区间 [起, 止)。"""
    spans: dict[str, tuple[int, int]] = {}
    current: tuple[str, int] | None = None
    for idx in range(start + 1, end):
        match = _ENTRY_ID.match(lines[idx])
        if not match:
            continue
        if current:
            spans[current[0]] = (current[1], idx)
        current = (match.group(1), idx)
    if current:
        spans[current[0]] = (current[1], end)
    return spans


def _unique_provider_id(model_id: str, used: set[str]) -> str:
    base = "provider-sf-" + re.sub(r"[^a-z0-9]+", "-", model_id.lower()).strip("-")
    candidate, seq = base, 2
    while candidate in used:
        candidate = f"{base}-{seq}"
        seq += 1
    used.add(candidate)
    return candidate


def _new_blocks(added: list[str], used_providers: set[str], eol: str) -> tuple[list[str], list[str]]:
    """生成新增模型条目与对应 Provider 配置的文本行。"""
    entry_lines: list[str] = []
    provider_lines: list[str] = []
    for model_id in added:
        provider_id = _unique_provider_id(model_id, used_providers)
        entry_lines += [
            f"    - id: {model_id}{eol}",
            f'      display_name: "{model_id}"{eol}',
            f'      vendor: "硅基流动"{eol}',
            f"      cost_tier: medium{eol}",
            f"      speed_tier: normal{eol}",
            f"      min_tier: free{eol}",
            f"      provider: {provider_id}{eol}",
            f"      status: active{eol}",
            f'      description: "sync_models 自动补齐，展示信息与倍率待人工完善"{eol}',
        ]
        provider_lines += [
            f"  {provider_id}:{eol}",
            f"    type: siliconflow{eol}",
            f"    model: {model_id}{eol}",
            f"    capability: {CAPABILITY}{eol}",
            f"    cost_per_unit: 0.0005{eol}",
            f"    timeout_ms: 60000{eol}",
            f"    retries: 1{eol}",
        ]
    return entry_lines, provider_lines


def _apply(path: Path, added: list[str], stale: list[str]) -> list[str]:
    """按行改写配置，保留注释与手写格式；写入前先校验结果仍可解析。"""
    lines, eol = _read_lines(path)
    start, end = _section_bounds(lines)
    spans = _entry_spans(lines, start, end)

    data, _ = _load_config(path)
    used_providers = set((data.get("providers") or {}).keys())
    entry_lines, provider_lines = _new_blocks(added, used_providers, eol)

    # 1) 失效项：从后往前改 status，避免行下标漂移
    notes: list[str] = []
    for model_id in sorted(stale, key=lambda m: spans.get(m, (0, 0))[0], reverse=True):
        span = spans.get(model_id)
        if not span:
            notes.append(f"{model_id}：配置中未找到该条目，已跳过")
            continue
        lo, hi = span
        target = next((i for i in range(lo, hi) if _ENTRY_STATUS.match(lines[i])), None)
        if target is not None:
            lines[target] = f"      status: offline{eol}"
        else:
            tail = hi
            while tail > lo + 1 and not lines[tail - 1].strip():
                tail -= 1
            lines.insert(tail, f"      status: offline{eol}")

    # 2) 新增项：追加到 models.text.chat 末尾
    if entry_lines:
        insert_at = end
        while insert_at > start + 1 and not lines[insert_at - 1].strip():
            insert_at -= 1
        lines[insert_at:insert_at] = entry_lines

    # 3) providers 段：插在图像 Provider 注释之前（没有该注释则追加到文末）
    if provider_lines:
        anchor = next(
            (i for i, line in enumerate(lines)
             if line.lstrip().startswith("# ----") and "硅基流动图像模型" in line),
            None,
        )
        block = provider_lines + [eol]
        if anchor is None:
            if lines and not lines[-1].endswith(("\n", "\r")):
                lines[-1] += eol
            lines.extend(block)
        else:
            lines[anchor:anchor] = block

    new_text = "".join(lines)
    try:
        parsed = yaml.safe_load(new_text) or {}
    except yaml.YAMLError as exc:
        raise RuntimeError(f"改写后的配置无法解析，已放弃写入：{exc}") from exc
    kept = {str(item["id"]) for item in (parsed.get("models") or {}).get(CAPABILITY, [])
            if isinstance(item, dict) and item.get("id")}
    missing = [m for m in added if m not in kept]
    if missing:
        raise RuntimeError(f"改写结果缺少新增模型 {missing}，已放弃写入")
    parsed_providers = set((parsed.get("providers") or {}).keys())
    if len(parsed_providers) != len(used_providers):
        raise RuntimeError("改写结果的 providers 段条目数异常，已放弃写入")

    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.writelines(lines)
    return notes


def _print_group(title: str, items: list[str], mark: str) -> None:
    if not items:
        print(f"{title}：0 条（无）")
        return
    print(f"{title}：{len(items)} 条")
    for item in items:
        print(f"  {mark} {item}")


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    settings = get_settings()
    path = (args.config or Path(settings.providers_config_path)).resolve()
    if not path.exists():
        print(f"配置文件不存在：{path}", file=sys.stderr)
        return 1

    api_key = settings.siliconflow_api_key.strip()
    if not api_key:
        print("未配置 SILICONFLOW_API_KEY，无法拉取线上模型目录（请在 .env 中填写）", file=sys.stderr)
        return 1
    timeout = args.timeout or settings.siliconflow_timeout_ms / 1000
    try:
        online = asyncio.run(remote_model_ids(api_key, settings.siliconflow_base_url, timeout))
    except ProviderError as exc:
        print(f"拉取线上模型失败：{exc}（{exc.code}）", file=sys.stderr)
        return 1

    data, entries = _load_config(path)
    configured = [str(e["id"]) for e in entries]
    online_set, configured_set = set(online), set(configured)
    candidates = [m for m in online if is_valid_model_id(m) and (args.all or _is_chat_candidate(m))]
    added = sorted(m for m in candidates if m not in configured_set)
    statuses = {str(e["id"]): str(e.get("status", "active")) for e in entries}
    gone = [m for m in configured if m not in online_set]
    # 已经标过 offline 的不再重复提示写回，避免每次运行都要求确认
    stale = [m for m in gone if statuses[m] != "offline"]
    kept_offline = [m for m in gone if statuses[m] == "offline"]

    active = sum(1 for e in entries if str(e.get("status", "active")) == "active")
    print(f"配置：{path}")
    print(f"线上目录：{len(online)} 个模型，其中候选对话模型 {len(candidates)} 个")
    print(f"models.{CAPABILITY}：{len(entries)} 条（active {active}，其余 {len(entries) - active}）")
    print()
    _print_group("新增（线上有、配置无）", added, "+")
    _print_group("失效（配置有、线上无）", stale, "-")
    if kept_offline:
        print(f"已标记 offline 且线上仍无：{len(kept_offline)} 条（无需处理）")

    fallbacks = set(((data.get("routing") or {}).get(CAPABILITY) or {}).get("fallback") or [])
    defaults = {str(e["id"]) for e in entries if e.get("default")}
    for model_id in stale:
        if model_id in fallbacks:
            print(f"  注意：{model_id} 仍被 routing.{CAPABILITY}.fallback 引用，下线后故障转移会跳过它")
        if model_id in defaults:
            print(f"  注意：{model_id} 是默认模型（default: true），下线后需要另选默认模型")

    if not added and not stale:
        print("配置与线上目录一致，无需写回。")
        return 0

    print()
    if args.dry_run:
        print("dry-run：未写回配置。")
        return 0
    if not args.yes:
        if not sys.stdin or not sys.stdin.isatty():
            print("当前不是交互终端，按「未确认不改文件」处理：配置未写回；确认无误可加 --yes 重跑。")
            return 0
        try:
            answer = input("确认以上改动写回配置文件？[y/N] ")
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer.strip().lower() not in {"y", "yes"}:
            print("已取消，配置文件未改动。")
            return 0

    try:
        notes = _apply(path, added, stale)
    except (RuntimeError, ValueError) as exc:
        print(f"写回失败：{exc}", file=sys.stderr)
        return 1
    for note in notes:
        print(f"  {note}")
    print(f"已写回：新增 {len(added)} 条、标记 offline {len(stale)} 条 → {path}")
    if added:
        print("新增条目使用占位展示信息（display_name / price_multiplier 等），建议人工完善后再启用。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
