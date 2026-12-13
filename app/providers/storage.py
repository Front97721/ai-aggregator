"""生成产物的持久化：把供应商返回的临时图片 URL / base64 落到本机可访问目录。

为什么要落盘：硅基流动 /images/generations 返回的 URL 是带有效期的临时链接，
直接透传给前端会导致「刚生成能看、过一会儿 404」。这里下载/解码后写入
uploads/generated/，再用 public_base_url 拼成稳定绝对地址；配置了阿里云 OSS
时同理可改为 put_object（见 api/files.py 的实现）。

原则：绝不伪造地址。下载失败时保留上游返回的真实 URL，并明确标记来源。
"""
from __future__ import annotations

import base64
import binascii
import logging
import uuid
from pathlib import Path

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

_SUBDIR = "generated"


def public_url(relative_key: str) -> str:
    """把 uploads/ 下的相对 key 拼成前端可直接加载的绝对 URL。"""
    base = get_settings().public_base_url.rstrip("/")
    return f"{base}/static/{relative_key}"


def _write(content: bytes, suffix: str = ".png") -> str:
    settings = get_settings()
    key = f"{_SUBDIR}/{uuid.uuid4().hex}{suffix}"
    dest: Path = settings.upload_dir / key
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return public_url(key)


def _decode_data_uri(uri: str) -> tuple[bytes, str] | None:
    """解析 data:image/png;base64,xxx，返回 (字节, 扩展名)。"""
    if not uri.startswith("data:") or "," not in uri:
        return None
    head, payload = uri.split(",", 1)
    mime = head[5:].split(";", 1)[0].lower()
    try:
        raw = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not raw:
        return None
    ext = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
        "image/gif": ".gif",
    }.get(mime, ".png")
    return raw, ext


async def persist_generated(files: list[str], timeout: float = 30.0) -> list[str]:
    """把供应商产物转为持久可访问 URL；失败时返回上游真实 URL（不伪造）。"""
    out: list[str] = []
    for item in files:
        decoded = _decode_data_uri(item)
        if decoded:
            raw, ext = decoded
            out.append(_write(raw, ext))
            continue
        if not item.startswith(("http://", "https://")):
            # 无法识别的来源：原样返回，不猜测、不伪造
            out.append(item)
            continue
        try:
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                resp = await client.get(item)
            if resp.status_code != 200 or not resp.content:
                raise ValueError(f"download status {resp.status_code}")
            ctype = (resp.headers.get("content-type") or "").split(";", 1)[0].lower()
            ext = {
                "image/png": ".png",
                "image/jpeg": ".jpg",
                "image/webp": ".webp",
            }.get(ctype, ".png")
            out.append(_write(resp.content, ext))
        except (httpx.RequestError, ValueError) as exc:
            # 保留上游真实地址，保证结果不是假数据；仅记录可诊断信息
            logger.warning("生成图片落盘失败，改用上游原始地址：%s", type(exc).__name__)
            out.append(item)
    return out
